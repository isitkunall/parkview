"""The single analysis worker: one job at a time, at most one scheduled job per interval."""

from __future__ import annotations

import json
import logging
import secrets
import sqlite3
import time
from pathlib import Path

import cv2
import numpy as np

from .batch import (
    BatchBusy,
    Job,
    JobFailed,
    claim,
    fail,
    publish,
    record_failure,
    recover,
    slot_of,
)
from .bookings import expire_lapsed
from .clip import ClipError, frames_at, last_moment
from .clock import ClockError, clock_for, wall_ms
from .config import Config
from .db import connect, get_meta, set_meta, write_tx
from .keep import clean
from .vision import Camera, Detector, Result, Settings, VisionError

log = logging.getLogger("parking")
LEASE_MS = 60_000
CLEAN_EVERY_MS = 3_600_000
IMAGE_GRACE_MS = 2 * 60_000
REQUEST = "analysis_request"


class LeaseHeld(Exception):
    """Another worker is running."""


def request_job(con: sqlite3.Connection, job: Job) -> None:
    """Ask the worker for one analysis. Call inside a write transaction."""
    if (
        get_meta(con, REQUEST)
        or con.execute(
            "SELECT 1 FROM batch WHERE facility_id = ? AND status = 'running'", (job.facility,)
        ).fetchone()
    ):
        raise BatchBusy
    set_meta(con, REQUEST, json.dumps(job.__dict__))


def busy(con: sqlite3.Connection) -> bool:
    running = con.execute("SELECT 1 FROM batch WHERE status = 'running'").fetchone()
    return bool(running or get_meta(con, REQUEST))


def worker_alive(con: sqlite3.Connection, now: int) -> bool:
    row = con.execute("SELECT expires_ms FROM lease WHERE name = 'worker'").fetchone()
    return bool(row and row["expires_ms"] > now)


class Analyser:
    """Turns a stored photo or clip into bay results. Keeps loaded detectors in memory."""

    def __init__(self, config: Config) -> None:
        self.config = config
        self._detectors: dict[int, Detector] = {}

    def detector(self, con: sqlite3.Connection, layout: int) -> Detector:
        if layout not in self._detectors:
            row = con.execute("SELECT * FROM layout WHERE id = ?", (layout,)).fetchone()
            shapes = con.execute(
                "SELECT bay_id, polygon_json FROM bay_shape WHERE layout_id = ? ORDER BY bay_id",
                (layout,),
            )
            data = {
                "image_size": [row["image_w"], row["image_h"]],
                "reference_sha256": row["reference_sha256"],
                "bays": [{"id": s[0], "polygon": json.loads(s[1])} for s in shapes],
            }
            folder = self.config.mode_dir / "layouts"
            settings = Settings.load(folder / f"{row['facility_id']}-{row['version']}.json")
            photo = _read(folder / f"{row['facility_id']}-{row['version']}.photo")
            self._detectors[layout] = Detector(Camera(data, photo, settings.patches), settings)
        return self._detectors[layout]

    def __call__(self, con: sqlite3.Connection, job: Job, layout: int) -> tuple[Result, int]:
        """Result and the time of the newest picture used."""
        media = con.execute("SELECT * FROM media WHERE id = ?", (job.media,)).fetchone()
        path = self.config.mode_dir / "media" / media["stored_name"]
        if media["deleted_ms"] or not path.is_file():
            raise JobFailed("file_missing")
        try:
            detector = self.detector(con, layout)
        except (VisionError, OSError) as error:
            raise JobFailed("not_calibrated") from error
        if media["kind"] == "still":
            return detector.analyse(_read(path)), job.capture_ms
        frames = frames_at(path, job.moment_ms)
        behind = job.moment_ms - round(frames[-1].at_ms)
        results = [detector.analyse(f.image) for f in frames]
        return detector.combine(results), job.capture_ms - behind


def _read(path: Path) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise JobFailed("damaged_image")
    return image


class Worker:
    def __init__(self, config: Config, analyse=None, clock=None, wall=wall_ms) -> None:
        self.config, self.wall = config, wall
        self.clock = clock or clock_for(config.mode)
        self.analyse = analyse or Analyser(config)
        self.owner = secrets.token_hex(8)
        self.con = connect(config.db_path, config.mode)
        self.next_clean = 0
        self.scheduled = config.mode != "replay"  # in replay, only the operator moves on

    def start(self) -> None:
        self.renew()
        if count := recover(self.con):
            log.warning("worker closed %s interrupted run(s)", count)

    def renew(self) -> None:
        now = self.wall()
        changed = self.con.execute(
            "INSERT INTO lease VALUES ('worker', ?, ?) ON CONFLICT (name) DO UPDATE "
            "SET owner = excluded.owner, expires_ms = excluded.expires_ms "
            "WHERE lease.owner = excluded.owner OR lease.expires_ms <= ?",
            (self.owner, now + LEASE_MS, now),
        ).rowcount
        if not changed:
            raise LeaseHeld("Another worker is already running for this mode.")

    def stop(self) -> None:
        self.con.execute("DELETE FROM lease WHERE owner = ?", (self.owner,))
        self.con.close()

    def tick(self) -> int:
        """One round. Returns how many analyses were started."""
        self.renew()
        self._clean_up()
        started = self._requested()
        if self.scheduled:
            for row in self.con.execute(
                "SELECT id, interval_min FROM facility WHERE is_open = 1 "
                "AND current_layout IS NOT NULL ORDER BY id"
            ).fetchall():
                started += self._due(row["id"], row["interval_min"])
        return started

    def _clean_up(self) -> None:
        """Record ended holds, and once an hour delete old data.

        Pages already treat holds as ended before this runs.
        """
        if self.wall() >= self.next_clean:
            self.next_clean = self.wall() + CLEAN_EVERY_MS
            clean(self.config, self.con, self.wall())
        if get_meta(self.con, "replay_now_ms") is None and self.clock.simulated:
            return  # nothing loaded yet
        now = self.clock.now(self.con)
        if self.con.execute(
            "SELECT 1 FROM allocation WHERE status = 'held' AND hold_expires_ms <= ? "
            "UNION ALL SELECT 1 FROM advance_request WHERE status = 'pending' "
            "AND window_end_ms <= ?",
            (now, now),
        ).fetchone():
            with write_tx(self.con):
                expire_lapsed(self.con, now)

    def _requested(self) -> int:
        with write_tx(self.con):
            text = get_meta(self.con, REQUEST)
            if not text:
                return 0
            job = Job(**json.loads(text))
            self.con.execute("DELETE FROM meta WHERE key = ?", (REQUEST,))
            try:
                batch, new = claim(self.con, job)
            except (BatchBusy, JobFailed) as error:
                log.warning("requested run not started: %s", type(error).__name__)
                return 0
        return self._run(job, batch) if new else 0

    def _due(self, facility: str, interval: int) -> int:
        """At most one run for the current interval. Missed intervals are reported, not repeated."""
        now = self.clock.now(self.con)
        slot = slot_of(now, interval)
        with write_tx(self.con):
            last = self.con.execute(
                "SELECT MAX(slot_ms) FROM batch WHERE facility_id = ?", (facility,)
            ).fetchone()[0]
            if last is not None and last >= slot:
                return 0
            step = interval * 60_000
            missed = (slot - last) // step - 1 if last is not None else 0
            if missed > 0:
                record_failure(self.con, facility, slot - step, f"missed_runs_{missed}")
            media = self.con.execute(
                "SELECT m.* FROM media m WHERE m.facility_id = ? AND m.deleted_ms IS NULL "
                "AND m.original_capture_ms <= ? AND m.original_capture_ms > ? "
                "AND NOT EXISTS (SELECT 1 FROM batch b WHERE b.media_id = m.id) "
                "ORDER BY m.original_capture_ms DESC LIMIT 1",
                (facility, now + 5_000, now - step - IMAGE_GRACE_MS),
            ).fetchone()
            if media is None:
                if now >= slot + IMAGE_GRACE_MS:
                    record_failure(self.con, facility, slot, "no_image")
                return 0
            moment = self._moment(media)
            job = Job(facility, media["id"], media["original_capture_ms"] + moment, slot, moment)
            try:
                batch, new = claim(self.con, job)
            except BatchBusy:
                return 0
        return self._run(job, batch) if new else 0

    def _moment(self, media: sqlite3.Row) -> int:
        if media["kind"] == "still":
            return 0
        try:
            return last_moment(self.config.mode_dir / "media" / media["stored_name"])
        except ClipError:
            return 0  # the run will fail with a clear reason

    def _run(self, job: Job, batch: int) -> int:
        layout = self.con.execute("SELECT layout_id FROM batch WHERE id = ?", (batch,)).fetchone()
        try:
            result, capture = self.analyse(self.con, job, layout[0])
            if result.reason:
                raise JobFailed(result.reason)
            status = publish(self.con, batch, result, capture, lambda: self.clock.now(self.con))
            log.info("batch %s %s", batch, status)
        except JobFailed as error:
            fail(self.con, batch, str(error))
            log.warning("batch %s failed: %s", batch, error)
        except ClipError as error:
            fail(self.con, batch, f"clip_{error.code}")
        except ClockError:
            fail(self.con, batch, "clock_moved_back")
        except Exception as error:  # a fault in one image must not stop the worker
            fail(self.con, batch, "analysis_error")
            log.error("batch %s failed: %s", batch, type(error).__name__)
        return 1

    def loop(self, pause_s: float = 1.0) -> None:
        self.start()
        try:
            while True:
                try:
                    self.tick()
                except ClockError as error:
                    log.error("schedule paused: %s", error)
                except sqlite3.OperationalError as error:
                    log.error("database busy: %s", type(error).__name__)
                time.sleep(pause_s)
        finally:
            self.stop()
