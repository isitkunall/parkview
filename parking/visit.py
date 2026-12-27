"""Visitor actions and pages: hold, arrive, extend, leave, plan ahead."""

from __future__ import annotations

import re
import sqlite3
from datetime import datetime
from types import SimpleNamespace

from flask import Flask, Response, g, jsonify, redirect, request, url_for

from . import bookings, passes
from . import security as sec
from .availability import LABELS, Snapshot
from .clock import IST
from .common import ApiError, database
from .network import phone_base
from .operate import parse_time
from .pages import STAYS, wanted_stay
from .route import best_route
from .scene import draw, load_scene

KEY = re.compile(r"[A-Za-z0-9_-]{16,64}")
RECENT_MS = 30 * 60_000
BAY = re.compile(r"[A-Za-z0-9-]{0,16}")


def number(body: dict, name: str, low: int, high: int) -> int:
    """A whole number in range. Forms send text, the API must send a number."""
    value = body.get(name)
    if isinstance(value, str) and not request.path.startswith("/api/") and value.isdecimal():
        value = int(value[:9])
    if type(value) is not int or not low <= value <= high:
        raise ApiError(
            400, "invalid_input", f"'{name}' must be a whole number from {low} to {high}."
        )
    return value


def register(app: Flask, web: SimpleNamespace) -> None:
    config, clock = web.config, web.clock
    strangers = sec.Limiter(20, 60_000)  # nobody can try many pass codes

    def form_values() -> dict:
        """Hidden fields. Each page view has a new key, so a double tap counts once."""
        session = g.operator or web.visitor_token()
        return {"token": sec.form_token(config.secret_key, session), "key": sec.new_token()}

    def start() -> str:
        """Checks that every visitor change needs. Returns the visitor's cookie value."""
        web.limited()
        web.check_form_token()
        if not g.visitor:
            raise ApiError(403, "bad_token", "This page is out of date. Reload it and try again.")
        return g.visitor

    def run(details: dict, action) -> tuple[int, dict]:
        key = request.headers.get("Idempotency-Key") or request.form.get("key") or ""
        if not KEY.fullmatch(key):
            raise ApiError(400, "invalid_input", "'Idempotency-Key' must have 16 to 64 characters.")
        if not is_api():  # the forms on one page share a key, so tell them apart
            key = sec.digest(f"{key}:{request.path}")
        db = database()
        now = clock.now(db)
        return bookings.once(
            db,
            g.visitor,
            key,
            {"call": request.path.removeprefix("/api")} | details,
            now,
            lambda visitor: action(db, visitor, now),
        )

    def is_api() -> bool:
        return request.path.startswith("/api/")

    def answer(result: tuple[int, dict]) -> Response | tuple[Response, int]:
        if is_api():
            return jsonify(result[1]), result[0]
        where = "my_route" if request.form.get("from") == "route" else "mine"
        return redirect(url_for(where), 303)

    def errors_on(page) -> None:
        if not is_api():
            g.page = page

    # ---- what this visitor has -------------------------------------------

    def booking(db: sqlite3.Connection, now: int) -> sqlite3.Row | None:
        """The current booking, or one that ended a short time ago."""
        return db.execute(
            "SELECT *, status = 'held' AND hold_expires_ms <= :now AS lapsed FROM allocation "
            "WHERE visitor_id = :who AND (status IN ('held', 'active') OR ended_ms > :recent) "
            "AND status <> 'moved' "
            "ORDER BY status IN ('held', 'active') DESC, held_ms DESC LIMIT 1",
            {"who": sec.visitor_id(db, g.visitor), "now": now, "recent": now - RECENT_MS},
        ).fetchone()

    def visitor_view(name: str, s: Snapshot) -> dict:
        row = booking(database(), s.now)
        current = row if row and row["status"] in ("held", "active") and not row["lapsed"] else None
        return {"booking": current, "limits": bookings.STAY, **form_values()}

    web.visitor_view = visitor_view

    def ticket(row: sqlite3.Row) -> dict:
        """The pass of a current booking. Its QR holds the code or a link with it, nothing else."""
        code = passes.show_code(passes.pass_code(config.secret_key, row["id"]))
        base = phone_base(config.public_base_url)
        text = base + url_for("show_pass", code=code) if base else code
        return {"code": code, "qr": passes.qr_picture(text, "qr")}

    def my_page(problem: str | None, code: str | None = None, page: str = "driver/mine.html"):
        db = database()
        now = clock.now(db)
        row, s, route = booking(db, now), None, None
        conflict = moved = False
        current = bool(row and row["status"] in ("held", "active") and not row["lapsed"])
        if page != "driver/mine.html" and not (current and row["status"] == "held"):
            return redirect(url_for("mine"))
        if row:
            s = web.current(row["facility_id"])
            if row["status"] == "held" and not row["lapsed"]:
                moved = db.execute(
                    "SELECT bay_id FROM allocation WHERE visitor_id = ? AND status = 'moved' "
                    "AND ended_ms = ? AND facility_id = ? ORDER BY rowid DESC LIMIT 1",
                    (row["visitor_id"], row["held_ms"], row["facility_id"]),
                ).fetchone()
                begin = s.site.bays[moved["bay_id"]]["node"] if moved else None
                route = best_route(s.site, [row["bay_id"]], start=begin)
                conflict = bool(
                    db.execute(
                        "SELECT 1 FROM observation o "
                        "JOIN facility f ON f.current_batch = o.batch_id "
                        "JOIN batch b ON b.id = o.batch_id WHERE f.id = ? AND o.bay_id = ? "
                        "AND o.state = 'occupied' AND b.capture_ms > ?",
                        (row["facility_id"], row["bay_id"], row["held_ms"]),
                    ).fetchone()
                )
        requests = db.execute(
            "SELECT r.*, f.name FROM advance_request r JOIN facility f ON f.id = r.facility_id "
            "WHERE visitor_id = ? AND status = 'pending' AND window_end_ms > ? "
            "ORDER BY window_start_ms",
            (sec.visitor_id(db, g.visitor), now),
        ).fetchall()
        return web.page(
            page,
            now,
            b=row,
            s=s,
            route=route,
            moved=moved["bay_id"] if moved else None,
            conflict=conflict,
            ticket=ticket(row) if current else None,
            drawing=draw(load_scene(s.facility), s.site, s.bays, route, row["bay_id"])
            if current
            else None,
            labels=LABELS,
            requests=requests,
            early=bookings.EARLY_MS,
            report=bookings.REPORT_MS,
            extend=bookings.EXTEND,
            room=bookings.MAX_STAY,
            ticking=not clock.simulated,
            problem=problem,
            code=code,
            **form_values(),
        )

    @app.get("/me")
    def mine() -> str:
        return my_page(None)

    @app.get("/me/route")
    def my_route() -> str:
        return my_page(None, page="driver/route.html")

    # ---- pass ------------------------------------------------------------

    @app.get("/pass/<code>")
    def show_pass(code: str) -> str:
        """Only the visitor who booked sees details. Everyone else gets the same plain page."""
        letters = passes.read_code(code)
        if letters is None:
            raise ApiError(404, "not_found", "That is not a pass code.")
        db = database()
        now = clock.now(db)
        row = booking(db, now)
        if row and sec.same(passes.pass_code(config.secret_key, row["id"]), letters):
            if row["status"] in ("held", "active") and not row["lapsed"]:
                s = web.current(row["facility_id"])
                return web.page(
                    "driver/pass.html", now, b=row, s=s, ticket=ticket(row), labels=LABELS
                )
            return my_page(None)
        if wait := strangers.take(request.remote_addr or "-", web.now()):
            raise ApiError(429, "slow_down", "Too many attempts. Please wait.", wait // 1000 + 1)
        return web.page(
            "driver/pass_other.html",
            now,
            code=passes.show_code(letters),
            staff=sec.use_operator(db, g.operator, web.now()),
        )

    # ---- hold and stay ---------------------------------------------------

    @app.post("/api/f/<name>/holds")
    @app.post("/f/<name>/holds")
    def hold(name: str) -> Response:
        start()
        web.facility(name)
        errors_on(lambda problem: web.phone_page(name, problem))
        body = web.fields({"stay_minutes", "seen_version", "bay"})
        stay = number(body, "stay_minutes", *bookings.STAY)
        bay = body.get("bay")
        if bay is not None and not (isinstance(bay, str) and BAY.fullmatch(bay)):
            raise ApiError(400, "invalid_input", "'bay' must be a bay number such as A03.")
        if bay == "" and not is_api():
            bay = None  # "Choose for me"
        seen = number(body, "seen_version", 0, 999_999_999) if "seen_version" in body else None
        return answer(
            run(
                {"stay": stay} | ({} if bay is None else {"bay": bay}),
                lambda db, who, now: bookings.hold(db, who, name, stay, now, seen, bay),
            )
        )

    @app.post("/api/allocations/<name>/check-in")
    @app.post("/allocations/<name>/check-in")
    def check_in(name: str) -> Response:
        start()
        errors_on(my_page)
        seen = number(web.fields({"expected_version"}), "expected_version", 1, 999_999_999)
        return answer(
            run({"seen": seen}, lambda db, who, now: bookings.check_in(db, who, name, seen, now))
        )

    @app.post("/api/allocations/<name>/extend")
    @app.post("/allocations/<name>/extend")
    def extend(name: str) -> Response:
        start()
        errors_on(my_page)
        body = web.fields({"add_minutes", "expected_version"})
        add = number(body, "add_minutes", *bookings.EXTEND)
        seen = number(body, "expected_version", 1, 999_999_999)
        return answer(
            run(
                {"add": add, "seen": seen},
                lambda db, who, now: bookings.extend(db, who, name, add, seen, now),
            )
        )

    @app.post("/api/allocations/<name>/<any(release, cancel, taken):action>")
    @app.post("/allocations/<name>/<any(release, cancel, taken):action>")
    def finish(name: str, action: str) -> Response:
        start()
        errors_on(my_page)
        change = {
            "release": bookings.release,
            "cancel": bookings.cancel,
            "taken": bookings.taken,
        }[action]
        return answer(run({}, lambda db, who, now: change(db, who, name, now)))

    # ---- plan ahead ------------------------------------------------------

    def request_html(name: str, problem: str | None) -> str:
        s = web.current(name)
        low, high = (s.now + ahead for ahead in bookings.AHEAD_MS)
        low, high = low + 60_000 - low % 60_000, high - high % 60_000  # whole minutes
        begin, end = (datetime.fromtimestamp(m / 1000, IST).isoformat() for m in (low, high))
        asked = (request.form.get("window_start") or request.args.get("when") or "")[:16]
        return web.page(
            "driver/request.html",
            s.now,
            s=s,
            stays=STAYS,
            stay=wanted_stay(bookings.STAY),
            low=low,
            high=high,
            limits=bookings.STAY,
            when=asked if begin[:16] <= asked <= end[:16] else begin[:16],
            problem=problem,
            **form_values(),
        )

    @app.get("/f/<name>/request")
    def request_page(name: str) -> str:
        return request_html(name, None)

    @app.post("/api/f/<name>/requests")
    @app.post("/f/<name>/requests")
    def ask_ahead(name: str) -> Response | str:
        start()
        web.facility(name)
        errors_on(lambda problem: request_html(name, problem))
        body = web.fields({"window_start", "stay_minutes"})
        stay = number(body, "stay_minutes", *bookings.STAY)
        begin = parse_time(body.get("window_start"))
        status, result = run(
            {"start": begin, "stay": stay},
            lambda db, who, now: bookings.ask_ahead(
                db, who, name, begin, stay, now, config.secret_key
            ),
        )
        code = bookings.request_code(config.secret_key, result["request"])
        if is_api():
            return jsonify(result | {"code": code}), status
        return my_page(None, code)  # shown here once; the code itself is not saved

    @app.post("/api/requests/<name>/<any(cancel, redeem):action>")
    @app.post("/requests/<name>/<any(cancel, redeem):action>")
    def change_request(name: str, action: str) -> Response:
        start()
        errors_on(my_page)
        change = bookings.cancel_request if action == "cancel" else bookings.redeem
        return answer(run({}, lambda db, who, now: change(db, who, name, now)))

    @app.post("/api/requests/recover")
    @app.post("/requests/recover")
    def recover() -> Response:
        token = start()
        errors_on(my_page)
        code = web.fields({"code"}).get("code")
        if not isinstance(code, str) or len(code) > 40:
            raise ApiError(400, "invalid_input", "Enter the 10-character code.")
        db = database()
        found = bookings.recover(db, token, re.sub(r"[\s-]", "", code).upper(), clock.now(db))
        return answer((200, {"request": found, "status": "pending"}))
