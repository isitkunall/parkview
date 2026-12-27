"""Staff pages and actions: replay, photos, results, bookings, pass check and phone link."""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import cv2
import numpy as np
from flask import Flask, Response, g, jsonify, redirect, request, url_for

from . import bookings, network, passes, replay
from . import security as sec
from .availability import LABELS, camera_status, snapshot
from .batch import BatchBusy, Job, slot_of
from .clip import ClipError, last_moment
from .clock import IST, ClockError, ist_clock, to_iso
from .common import ApiError, database
from .db import write_tx
from .intake import IntakeError, store_media
from .keep import forget_file
from .scene import draw, load_scene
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


ANSWERS = {  # what staff see for each result of a pass check
    "valid": {"title": "Valid pass", "todo": "Let the car in, then confirm the check-in."},
    "checked_in": {"title": "Checked in", "todo": "The stay has started. Show the driver the bay."},
    "already_checked": {
        "title": "Already checked",
        "todo": "Someone used this pass before. Ask the driver to show the live page.",
    },
    "expired": {"title": "Expired", "todo": "The hold ended. The driver can ask for a new bay."},
    "cancelled": {"title": "Cancelled", "todo": "The visitor cancelled this booking."},
    "moved": {"title": "Moved to another bay", "todo": "Ask the driver to open the new pass."},
    "ended": {"title": "Ended", "todo": "This stay is over."},
    "unknown": {"title": "Not our pass", "todo": "Check the code and try again."},
    "no_code": {"title": "No QR found", "todo": "Hold the pass closer, or type the code."},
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


PLACES = {  # the page a form came from, so staff stay where they were
    "vision": "vision_page",
    "bookings": "bookings_page",
}


def register(app: Flask, web: SimpleNamespace) -> None:
    config, clock, operator_only = web.config, web.clock, web.operator_only

    def back(message: str) -> Response:
        place = PLACES.get(request.form.get("from", ""), "operator_page")
        return redirect(url_for(place, done=message), 303)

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
                    "s": (s := snapshot(db, name, moment)) if moment else None,
                    "drawing": draw(load_scene(name), s.site, s.bays)
                    if moment and s.site
                    else None,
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
        return staff_page(
            "operator/overview.html",
            moment,
            problem,
            sites=sites,
            step=done,
            steps=total,
            labels=LABELS,
            phone=network.phone_status(config),
        )

    def staff_page(template: str, moment: int | None, problem: str | None, **values) -> str:
        db = database()
        return web.page(
            template,
            moment,
            token=sec.form_token(config.secret_key, g.operator),
            busy=busy(db),
            alive=worker_alive(db, web.now()),
            problem=problem,
            done=DONE.get(request.args.get("done", "")),
            **values,
        )

    def staff_get(address: str, name: str, html) -> None:
        """One staff page. Without a login it goes to the login page."""

        def view() -> Response | str:
            if not sec.use_operator(database(), g.operator, web.now()):
                return redirect(url_for("login_page"))
            return html(None)

        app.add_url_rule(address, name, view)

    # ---- vision ----------------------------------------------------------

    def picture_of(db: sqlite3.Connection, batch: sqlite3.Row) -> dict:
        """One checked photo with the saved result of every bay. Nothing is worked out again."""
        layout = db.execute("SELECT * FROM layout WHERE id = ?", (batch["layout_id"],)).fetchone()
        bays = [
            {
                "id": r["bay_id"],
                "state": r["state"],
                "score": r["score"],
                "points": " ".join(f"{x},{y}" for x, y in shape),
                "at": [sum(p[i] for p in shape) / len(shape) for i in (0, 1)],
            }
            for r in db.execute(
                "SELECT s.bay_id, s.polygon_json, o.state, o.score FROM bay_shape s "
                "LEFT JOIN observation o ON o.bay_id = s.bay_id AND o.batch_id = ? "
                "WHERE s.layout_id = ? ORDER BY s.bay_id",
                (batch["id"], batch["layout_id"]),
            )
            for shape in [json.loads(r["polygon_json"])]
        ]
        media = db.execute("SELECT * FROM media WHERE id = ?", (batch["media_id"],)).fetchone()
        return {
            "id": batch["id"],
            "at": batch["capture_ms"] or batch["slot_ms"],
            "status": batch["status"],
            "text": reason_text(batch["reason"]),
            "size": (layout["image_w"], layout["image_h"]),
            "bays": bays,
            "photo": media["id"]
            if media and media["kind"] == "still" and not media["deleted_ms"]
            else None,
            "kind": media["kind"] if media else None,
        }

    def vision_html(problem: str | None) -> str:
        db = database()
        try:
            moment = clock.now(db)
        except ClockError:
            moment = None
        sites = [
            r
            for r in db.execute("SELECT * FROM facility ORDER BY name").fetchall()
            if r["current_layout"]
        ]
        asked = request.args.get("site", "")
        site = next((r for r in sites if r["id"] == asked), sites[0] if sites else None)
        found, before, s = None, None, None
        if site and moment:
            s = snapshot(db, site["id"], moment)
            number = request.args.get("check", "")
            wanted = int(number[:9]) if number.isascii() and number.isdecimal() else None
            rows = db.execute(
                "SELECT * FROM batch WHERE facility_id = ? AND status <> 'running' "
                "AND (? IS NULL OR id <= ?) ORDER BY id DESC LIMIT 12",
                (site["id"], wanted, wanted),
            ).fetchall()
            if rows and wanted in (None, rows[0]["id"]):
                found = picture_of(db, rows[0])
                older = [r for r in rows[1:] if r["status"] in ("published", "superseded")]
                before = picture_of(db, older[0]) if older else None
        changes = {}
        if found and before:
            old = {b["id"]: b["state"] for b in before["bays"]}
            changes = {
                b["id"]: old.get(b["id"]) for b in found["bays"] if old.get(b["id"]) != b["state"]
            }
        return staff_page(
            "operator/vision.html",
            moment,
            problem,
            sites=sites,
            site=site,
            s=s,
            found=found,
            before=before,
            changes=changes,
            method=METHOD,
            batches=history(db, site["id"]) if site else [],
            files=files(db, site["id"]) if site else [],
            drawing=draw(load_scene(s.facility), s.site, s.bays) if s and s.site else None,
            labels=LABELS,
        )

    # ---- bookings and pass check -----------------------------------------

    def bookings_html(problem: str | None) -> str:
        db = database()
        try:
            moment = clock.now(db)
        except ClockError:
            moment = None
        rows = [
            dict(r)
            | {"code": passes.show_code(passes.pass_code(config.secret_key, r["id"]))}
            | {"lapsed": bool(moment and r["status"] == "held" and r["hold_expires_ms"] <= moment)}
            for r in db.execute(
                "SELECT a.*, f.name, p.first_checked_ms FROM allocation a "
                "JOIN facility f ON f.id = a.facility_id "
                "LEFT JOIN pass_check p ON p.allocation_id = a.id "
                "ORDER BY a.status IN ('held', 'active') DESC, a.rowid DESC LIMIT 40"
            )
        ]
        plans = db.execute(
            "SELECT r.*, f.name FROM advance_request r JOIN facility f ON f.id = r.facility_id "
            "WHERE r.status = 'pending' AND r.window_end_ms > ? "
            "ORDER BY r.window_start_ms LIMIT 40",
            (moment or 0,),
        ).fetchall()
        return staff_page("operator/bookings.html", moment, problem, rows=rows, plans=plans)

    def check_html(problem: str | None, result: dict | None = None) -> str:
        db = database()
        try:
            moment = clock.now(db)
        except ClockError:
            moment = None
        typed = request.args.get("code", "") if request.method == "GET" else ""
        return staff_page(
            "operator/check.html", moment, problem, result=result, typed=typed[:20], phrases=ANSWERS
        )

    def read_picture(data: bytes) -> str | None:
        """Read a QR in memory. The picture is not written anywhere by this program."""
        image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
        if image is None:
            raise ApiError(415, "unsupported_media", "Use a JPEG or PNG picture of the pass.")
        if max(image.shape[:2]) > 1600:
            k = 1600 / max(image.shape[:2])
            image = cv2.resize(image, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        reader = cv2.QRCodeDetector()
        for trial in (image, cv2.resize(image, None, fx=2, fy=2)):
            if text := reader.detectAndDecode(trial)[0]:
                return text
        return None

    def pass_answer(text: str | None) -> dict:
        if not text:
            return {"state": "no_code", **ANSWERS["no_code"]}
        code = passes.read_code(text)
        if code is None:
            return {"state": "unknown", **ANSWERS["unknown"]}
        db = database()
        now = clock.now(db)
        found = passes.check_pass(db, config.secret_key, code, now)
        answer = {"state": found.state, **ANSWERS[found.state], "code": passes.show_code(code)}
        if row := found.allocation:
            name = web.facility(row["facility_id"])["name"]
            zone = db.execute(
                "SELECT zone FROM bay WHERE facility_id = ? AND id = ?",
                (row["facility_id"], row["bay_id"]),
            ).fetchone()["zone"]
            end = row["departure_ms"] or row["hold_expires_ms"]
            answer |= {
                "bay": row["bay_id"],
                "zone": zone,
                "facility": name,
                "stay_minutes": row["stay_min"],
                "until": ist_clock(end, now),
                "arrived": row["status"] == "active",
                "can_confirm": row["status"] == "held"
                and found.state in ("valid", "already_checked"),
                "checked_at": ist_clock(found.checked_ms, now) if found.checked_ms else None,
            }
            if found.state == "valid":
                web.record("check_pass", row["facility_id"], row["bay_id"])
        return answer

    @app.post("/api/operator/check")
    @app.post("/operator/check", endpoint="check_pass_action")
    @operator_only
    def check_pass_action() -> Response | str:
        """A typed code, an uploaded picture, or one webcam picture as the whole body."""
        if not request.path.startswith("/api/"):
            g.page = check_html
        web.limited_scan()
        if request.mimetype.startswith("image/"):
            return jsonify(pass_answer(read_picture(request.get_data(cache=False))))
        file = request.files.get("picture")
        if file and file.filename:
            text = read_picture(file.read(8 * 1024 * 1024))
        else:
            text = web.fields({"code", "picture"}).get("code")
            if not isinstance(text, str) or not text.strip():
                raise ApiError(400, "invalid_input", "Type the code or choose a picture.")
        answer = pass_answer(text)
        if request.path.startswith("/api/"):
            return jsonify(answer)
        return check_html(None, answer)

    @app.post("/api/operator/check-in")
    @app.post("/operator/check-in", endpoint="confirm_check_in")
    @operator_only
    def confirm_check_in() -> Response | str:
        """Staff start the stay of a checked pass. A second try is refused, never repeated."""
        if not request.path.startswith("/api/"):
            g.page = check_html
        web.limited_scan()
        text = web.fields({"code"}).get("code")
        code = passes.read_code(text) if isinstance(text, str) else None
        db = database()
        now = clock.now(db)
        found = passes.find_pass(db, config.secret_key, code, now) if code else None
        if found is None or found.allocation is None:
            raise ApiError(404, "not_found", "That is not a pass of this website.")
        row = bookings.check_in_by_operator(db, found.allocation["id"], now)
        web.record("check_in", row["facility_id"], row["bay_id"])
        result = pass_answer(code) | {"state": "checked_in", **ANSWERS["checked_in"]}
        if request.path.startswith("/api/"):
            return jsonify(result)
        return check_html(None, result)

    def phone_html(problem: str | None) -> str:
        sites = database().execute("SELECT id, name FROM facility ORDER BY name").fetchall()
        return staff_page(
            "operator/phone.html",
            None,
            problem,
            phone=network.phone_status(config),
            here=network.wifi_addresses(),
            sites=sites,
            command=network.COMMAND,
        )

    staff_get("/operator", "operator_page", operator_html)
    staff_get("/operator/vision", "vision_page", vision_html)
    staff_get("/operator/bookings", "bookings_page", bookings_html)
    staff_get("/operator/check", "check_page", check_html)
    staff_get("/operator/phone", "phone_link_page", phone_html)

    def show_errors_here() -> None:
        if not request.path.startswith("/api/"):
            place = request.form.get("from", "")
            g.page = {"vision": vision_html, "bookings": bookings_html}.get(place, operator_html)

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
        wide = 640 if request.args.get("small") else 1280
        small = cv2.resize(image, (wide, round(wide * image.shape[0] / image.shape[1])))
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
