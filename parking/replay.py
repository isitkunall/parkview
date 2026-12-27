"""Classroom replay: real stored photos shown in a fixed order with a simulated clock."""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from pathlib import Path

import cv2
import numpy as np

from .batch import BatchBusy, Job, slot_of
from .clock import from_iso
from .config import Config
from .db import get_meta, set_meta, write_tx
from .intake import IntakeError, store_media
from .worker import busy, request_job

PROCESSING_MS = 5_000  # simulated gap between a photo and its result
CHANGES = (None, "camera_moved", "no_image")


class ReplayError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _guard(con: sqlite3.Connection) -> None:
    if get_meta(con, "mode") not in ("replay", "test"):
        raise ReplayError("wrong_mode", "Replay is not available in live mode.")


def load_scenario(con: sqlite3.Connection, config: Config, media: Path, file: Path) -> int:
    """Store the scenario's photos and its order. Returns the number of steps."""
    _guard(con)
    try:
        plan = json.loads(file.read_text(encoding="utf-8"))
        with (media / "manifest.csv").open(encoding="utf-8-sig", newline="") as source:
            known = {r["file"]: r for r in csv.DictReader(source)}
        start, facility = from_iso(plan["start"]), plan["facility"]
        interval, steps = plan["interval_min"], plan["steps"]
        files = [s["file"] for s in steps]
        if interval not in (5, 10) or not steps or len(set(files)) < len(files):
            raise ValueError
        for step in steps:
            if step.get("change") not in CHANGES or step["file"] not in known:
                raise ValueError
            if known[step["file"]]["set"] == "unseen":
                raise ReplayError("invalid_input", "Unseen photos must not be used in a demo.")
    except (OSError, KeyError, TypeError, ValueError) as error:
        raise ReplayError("invalid_input", "The scenario file is not valid.") from error

    saved = []
    for number, step in enumerate(steps):
        at = start + number * interval * 60_000
        change = step.get("change")
        if change == "no_image":
            saved.append({"media": None, "capture_ms": at})
            continue
        data = (media / step["file"]).read_bytes()
        if change == "camera_moved":  # a real photo, shifted to imitate a knocked camera
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
            image = np.roll(image, 25 + number, axis=1)
            data = cv2.imencode(".jpg", image)[1].tobytes()
        original = from_iso(known[step["file"]]["captured_at"])
        try:
            stored = store_media(
                con,
                config.mode_dir / "media",
                facility=facility,
                kind="still",
                source="replay",
                stream=io.BytesIO(data),
                capture_ms=original,
                now=max(original, at),
                session=known[step["file"]]["session"],
            )
        except IntakeError as error:
            if error.code != "duplicate":
                raise ReplayError(error.code, str(error)) from error
            stored = error.media_id
        saved.append({"media": stored, "capture_ms": at})
    with write_tx(con):
        set_meta(con, "scenario", json.dumps({"facility": facility, "steps": saved}))
        con.execute("UPDATE facility SET interval_min = ? WHERE id = ?", (interval, facility))
        set_meta(con, "replay_start_ms", str(start))
        set_meta(con, "replay_now_ms", str(start))
    reset(con)
    return len(saved)


def progress(con: sqlite3.Connection) -> tuple[int, int]:
    """Steps shown so far, and steps in total."""
    plan = json.loads(get_meta(con, "scenario") or '{"steps": []}')
    return int(get_meta(con, "scenario_step") or 0), len(plan["steps"])


def next_step(con: sqlite3.Connection) -> int:
    """Move the simulated clock to the next photo and ask the worker to analyse it."""
    _guard(con)
    with write_tx(con):
        text = get_meta(con, "scenario")
        if not text:
            raise ReplayError("wrong_state", "No replay scenario is loaded.")
        plan, (done, total) = json.loads(text), progress(con)
        if done >= total:
            raise ReplayError("wrong_state", "The replay has ended. Reset it to start again.")
        if busy(con):
            raise ReplayError("batch_running", "An image is still being checked. Please wait.")
        step, facility = plan["steps"][done], plan["facility"]
        now = max(int(get_meta(con, "replay_now_ms")), step["capture_ms"] + PROCESSING_MS)
        set_meta(con, "replay_now_ms", str(now))
        set_meta(con, "scenario_step", str(done + 1))
        interval = con.execute(
            "SELECT interval_min FROM facility WHERE id = ?", (facility,)
        ).fetchone()[0]
        slot = slot_of(step["capture_ms"], interval)
        if step["media"] is None:
            from .batch import record_failure

            record_failure(con, facility, slot, "no_image")
        else:
            try:
                request_job(con, Job(facility, step["media"], step["capture_ms"], slot))
            except BatchBusy as error:
                raise ReplayError("batch_running", "An image is still being checked.") from error
    return done + 1


def reset(con: sqlite3.Connection) -> None:
    """Delete replay results and bookings and go back to the start. Photos and layouts stay."""
    _guard(con)
    with write_tx(con):
        if busy(con):
            raise ReplayError("batch_running", "An image is still being checked. Please wait.")
        con.execute("UPDATE facility SET current_batch = NULL, is_open = 1, version = version + 1")
        for table in (
            "advance_request",
            "pass_check",
            "allocation",
            "idempotency",
            "visitor",
            "observation",
            "batch",
        ):
            con.execute(f"DELETE FROM {table}")  # noqa: S608 - fixed names above
        con.execute("UPDATE bay_state SET is_blocked = 0, recheck_after_ms = NULL")
        set_meta(con, "scenario_step", "0")
        if start := get_meta(con, "replay_start_ms"):
            set_meta(con, "replay_now_ms", start)
