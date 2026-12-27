"""Operator page and actions: import, check, history, replay, close a bay."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import cv2
from flask import Flask, Response, g, jsonify, redirect, request, url_for

from . import bookings, replay
from . import security as sec
from .availability import camera_status
from .batch import BatchBusy, Job, slot_of
from .clip import ClipError, last_moment
from .clock import IST, ClockError, to_iso
from .common import ApiError, database
from .db import write_tx
from .intake import IntakeError, store_media
from .keep import forget_file
from .vision import METHOD
from .worker import busy, request_job, worker_alive

REASONS = {
    "camera_moved": "the camera view moved or was not recognised",
    "too_dark": "the picture is too dark",
    "too_bright": "the picture is too bright",
    "blurred": "the picture is blurred",
    "no_image": "no image arrived for this interval",
    "interrupted": "the check was stopped before it finished",
    "file_missing": "the file is no longer stored",
    "not_calibrated": "this car park has no detection settings",
    "layout_changed": "the car park layout changed during the check",
    "future_image": "the image time is in the future",
    "clock_moved_back": "the laptop clock moved backwards",
    "damaged_image": "the picture could not be read",
}


def reason_text(code: str | None) -> str:
    if not code:
        return ""
    if code.startswith("missed_runs_"):
        return f"{code.rsplit('_', 1)[1]} interval(s) passed without a check"
    if code.startswith("clip_"):
        return "the clip did not have enough clear frames at that moment"
    return REASONS.get(code, "the image could not be checked")


def parse_time(text: object) -> int:
    """A time without a zone is Indian time, as shown on the form."""
    try:
        moment = datetime.fromisoformat(str(text))
        if moment.tzinfo is None:
            moment = moment.replace(tzinfo=IST)
        return round(moment.timestamp() * 1000)
    except (ValueError, OverflowError, OSError) as error:
        raise ApiError(422, "bad_time", "Enter the date and time the image was taken.") from error


def register(app: Flask, web: SimpleNamespace) -> None:
    config, clock, operator_only = web.config, web.clock, web.operator_only

    def back(message: str) -> Response:
        return redirect(url_for("operator_page", done=message), 303)

    def answer(message: str, status: int = 200, /, **values) -> Response:
        """The API gets JSON, the page goes back to the operator screen."""
        if request.path.startswith("/api/"):
            return jsonify(**values), status
        return back(message)

    DONE = {
        "added": "File added. Choose Check to analyse it.",
        "asked": "Checking the image now.",
        "next": "Moved to the next snapshot.",
        "reset": "Replay reset. Results and bookings were deleted.",
        "deleted": "File deleted. Its results stay.",
        "bay": "Bay updated.",
        "ended": "Stay ended. The bay needs a new image before it is offered.",
    }

    def history(db: sqlite3.Connection, name: str) -> list[dict]:
        rows = db.execute(
            "SELECT b.*, (SELECT count(*) FROM observation o WHERE o.batch_id = b.id) AS bays, "
            "(SELECT count(*) FROM observation o WHERE o.batch_id = b.id "
            "AND o.state <> 'uncertain') AS decided FROM batch b WHERE facility_id = ? "
            "ORDER BY id DESC LIMIT 10",
            (name,),
        )
        return [
            {
                "id": r["id"],
                "at": r["capture_ms"] or r["slot_ms"],
                "status": r["status"],
                "reason": r["reason"],
                "text": reason_text(r["reason"]),
                "bays": r["bays"],
                "decided": r["decided"],
            }
            for r in rows
        ]

    def files(db: sqlite3.Connection, name: str) -> list[sqlite3.Row]:
        return db.execute(
            "SELECT m.*, (SELECT status FROM batch b WHERE b.media_id = m.id "
            "ORDER BY b.id DESC LIMIT 1) AS result FROM media m WHERE facility_id = ? "
            "AND source <> 'replay' AND deleted_ms IS NULL ORDER BY id DESC LIMIT 10",
            (name,),
        ).fetchall()

    def operator_html(problem: str | None) -> str:
        db = database()
        try:
            moment = clock.now(db)
        except ClockError:
            moment = None  # nothing loaded yet; the page explains what to do
        sites = []
        for row in db.execute("SELECT * FROM facility ORDER BY name").fetchall():
            name = row["id"]
            sites.append(
                {
                    "row": row,
                    "camera": camera_status(db, name, web.now()),
                    "batches": history(db, name),
                    "files": files(db, name),
                    "bays": db.execute(
                        "SELECT s.*, a.id AS stay, a.status AS stay_status FROM bay_state s "
                        "LEFT JOIN allocation a ON a.facility_id = s.facility_id "
                        "AND a.bay_id = s.bay_id AND a.status IN ('held', 'active') "
                        "WHERE s.facility_id = ? ORDER BY s.bay_id",
                        (name,),
                    ).fetchall(),
                }
            )
        done, total = replay.progress(db)
        return web.page(
            "operator.html",
            moment,
            token=sec.form_token(config.secret_key, g.operator),
            sites=sites,
            busy=busy(db),
            alive=worker_alive(db, web.now()),
            step=done,
            steps=total,
            problem=problem,
            done=DONE.get(request.args.get("done", "")),
        )

    @app.get("/operator")
    def operator_page() -> Response | str:
        if not sec.use_operator(database(), g.operator, web.now()):
            return redirect(url_for("login_page"))
        return operator_html(None)

    def show_errors_here() -> None:
        if not request.path.startswith("/api/"):
            g.page = operator_html

    # ---- images ----------------------------------------------------------

    @app.post("/api/operator/f/<name>/media")
    @app.post("/operator/f/<name>/media")
    @operator_only
    def add_media(name: str) -> Response:
        show_errors_here()
        web.facility(name)
        file, kind = request.files.get("file"), request.form.get("kind")
        if file is None or not file.filename:
            raise ApiError(400, "invalid_input", "Choose a file first.")
        if kind not in ("still", "clip"):
            raise ApiError(400, "invalid_input", "Choose photo or clip.")
        db = database()
        try:
            media = store_media(
                db,
                config.mode_dir / "media",
                facility=name,
                kind=kind,
                source="operator",
                stream=file.stream,
                capture_ms=parse_time(request.form.get("captured_at")),
                now=clock.now(db),
            )
        except IntakeError as error:
            raise web.intake_problem(error) from error
        web.record("import", name, str(media))
        return answer("added", 201, id=media)

    @app.get("/api/operator/f/<name>/media")
    @operator_only
    def list_media(name: str) -> Response:
        web.facility(name)
        return jsonify(
            media=[
                {
                    "id": r["id"],
                    "kind": r["kind"],
                    "source": r["source"],
                    "captured_at": to_iso(r["original_capture_ms"]),
                    "result": r["result"],
                }
                for r in files(database(), name)
            ]
        )

    def media_row(number: int) -> sqlite3.Row:
        row = database().execute("SELECT * FROM media WHERE id = ?", (number,)).fetchone()
        if row is None or row["deleted_ms"]:
            raise ApiError(404, "not_found", "We could not find that file.")
        return row

    def media_path(row: sqlite3.Row) -> Path:
        return config.mode_dir / "media" / row["stored_name"]

    @app.get("/api/operator/media/<int:number>/preview")
    @operator_only
    def preview(number: int) -> Response:
        row = media_row(number)
        image = cv2.imread(str(media_path(row))) if row["kind"] == "still" else None
        if image is None:
            raise ApiError(404, "not_found", "There is no preview for this file.")
        small = cv2.resize(image, (640, round(640 * image.shape[0] / image.shape[1])))
        return Response(cv2.imencode(".jpg", small)[1].tobytes(), mimetype="image/jpeg")

    @app.delete("/api/operator/media/<int:number>")
    @app.post("/operator/media/<int:number>/delete")
    @operator_only
    def delete_media(number: int) -> Response:
        show_errors_here()
        db, row = database(), media_row(number)
        if row["source"] == "replay":
            raise ApiError(409, "wrong_state", "This photo belongs to the replay.")
        with write_tx(db):
            if busy(db):
                raise ApiError(409, "batch_running", "An image is being checked. Please wait.")
            db.execute("UPDATE media SET deleted_ms = ? WHERE id = ?", (web.now(), number))
        forget_file(config, row["stored_name"])
        web.record("delete_media", row["facility_id"], str(number))
        return answer("deleted", id=number, deleted=True)

    # ---- checks ----------------------------------------------------------

    def need_worker() -> None:
        if not worker_alive(database(), web.now()):
            raise ApiError(
                503, "unavailable", "Image checking is not running. Start the worker first."
            )

    @app.get("/api/operator/f/<name>/batches")
    @operator_only
    def list_batches(name: str) -> Response:
        web.facility(name)
        return jsonify(
            running=busy(database()),
            batches=[
                {k: v for k, v in b.items() if k not in ("at", "text")}
                | {"captured_at": to_iso(b["at"])}
                for b in history(database(), name)
            ],
        )

    @app.post("/api/operator/f/<name>/batches")
    @app.post("/operator/f/<name>/batches")
    @operator_only
    def check_media(name: str) -> Response:
        show_errors_here()
        site, body = web.facility(name), web.fields({"media"})
        try:
            row = media_row(int(body["media"]))
        except (KeyError, TypeError, ValueError) as error:
            raise ApiError(400, "invalid_input", "'media' must be a file number.") from error
        if row["facility_id"] != name:
            raise ApiError(404, "not_found", "We could not find that file.")
        need_worker()
        moment = 0
        if row["kind"] == "clip":
            try:
                moment = last_moment(media_path(row))
            except ClipError as error:
                raise ApiError(422, "bad_image", "The clip could not be read.") from error
        db = database()
        with write_tx(db):
            if db.execute(
                "SELECT 1 FROM batch WHERE media_id = ? AND frame_ms = ? AND layout_id = ? "
                "AND method = ? AND status IN ('published', 'superseded')",
                (row["id"], moment, site["current_layout"], METHOD),
            ).fetchone():
                raise ApiError(409, "wrong_state", "This file was already checked.")
            slot = slot_of(clock.now(db), site["interval_min"])
            try:
                request_job(
                    db, Job(name, row["id"], row["original_capture_ms"] + moment, slot, moment)
                )
            except BatchBusy as error:
                raise ApiError(
                    409, "batch_running", "An image is being checked. Please wait."
                ) from error
        return answer("asked", 202, status="accepted")

    # ---- replay ----------------------------------------------------------

    def replay_problem(error: replay.ReplayError) -> ApiError:
        return ApiError(409, error.code, str(error))

    @app.post("/api/operator/replay/next")
    @app.post("/operator/replay/next")
    @operator_only
    def replay_next() -> Response:
        show_errors_here()
        if config.mode == "live":
            raise ApiError(409, "wrong_mode", "Replay is not available in live mode.")
        need_worker()
        try:
            step = replay.next_step(database())
        except replay.ReplayError as error:
            raise replay_problem(error) from error
        return answer("next", 202, step=step)

    @app.post("/api/operator/replay/reset")
    @app.post("/operator/replay/reset")
    @operator_only
    def replay_reset() -> Response:
        show_errors_here()
        if config.mode == "live":
            raise ApiError(409, "wrong_mode", "Replay is not available in live mode.")
        if web.fields({"confirm"}).get("confirm") != "RESET":
            raise ApiError(400, "invalid_input", "Type RESET to confirm.")
        try:
            replay.reset(database())
        except replay.ReplayError as error:
            raise replay_problem(error) from error
        web.record("replay_reset", None, None)
        return answer("reset", status="ok")

    @app.post("/api/operator/allocations/<name>/end")
    @app.post("/operator/allocations/<name>/end")
    @operator_only
    def end_stay(name: str) -> Response:
        """Support only, for example when a visitor lost their cookie."""
        show_errors_here()
        reason = web.fields({"reason"}).get("reason")
        if not isinstance(reason, str) or not 3 <= len(reason.strip()) <= 200:
            raise ApiError(400, "invalid_input", "Give a reason of 3 to 200 characters.")
        db = database()
        row = bookings.end_by_operator(db, name, clock.now(db))
        web.record("end_stay", row["facility_id"], f"{row['bay_id']}: {reason.strip()}")
        return answer("ended", allocation=name, status="ended")

    # ---- close or reopen a bay -------------------------------------------

    @app.post("/api/operator/f/<name>/bays/<bay>/<any(block, unblock):action>")
    @app.post("/operator/f/<name>/bays/<bay>/<any(block, unblock):action>")
    @operator_only
    def set_block(name: str, bay: str, action: str) -> Response:
        """Reopening needs a newer image before the bay is offered."""
        show_errors_here()
        web.limited()
        web.facility(name)
        blocked, db = int(action == "block"), database()
        with write_tx(db):
            changed = db.execute(
                "UPDATE bay_state SET is_blocked = ?, recheck_after_ms = CASE WHEN ? THEN "
                "recheck_after_ms ELSE MAX(COALESCE(recheck_after_ms, 0), ?) END "
                "WHERE facility_id = ? AND bay_id = ? AND is_blocked <> ?",
                (blocked, blocked, clock.now(db), name, bay, blocked),
            ).rowcount
            if changed:
                db.execute("UPDATE facility SET version = version + 1 WHERE id = ?", (name,))
                web.record(action, name, bay)
            elif not db.execute(
                "SELECT 1 FROM bay_state WHERE facility_id = ? AND bay_id = ?", (name, bay)
            ).fetchone():
                raise ApiError(404, "not_found", "We could not find that bay.")
        return answer("bay", bay=bay, blocked=bool(blocked), changed=bool(changed))
