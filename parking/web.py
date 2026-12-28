"""Web service: health, facilities, visitor status and the operator session."""

from __future__ import annotations

import hashlib
import io
import json
import logging
import re
import secrets
import sqlite3
import time
from collections.abc import Callable
from datetime import datetime
from functools import wraps
from pathlib import Path
from types import SimpleNamespace

from flask import Flask, Response, g, jsonify, redirect, render_template, request, url_for
from werkzeug.exceptions import HTTPException
from werkzeug.security import check_password_hash

from . import operate, pages, site, visit
from . import security as sec
from .availability import Snapshot, plain_name, snapshot
from .clock import IST, ClockError, clock_for, ist_clock, to_iso, wall_ms
from .common import ApiError, database
from .config import Config
from .db import DatabaseError
from .intake import IntakeError, store_media
from .network import on_laptop
from .route import best_route

log = logging.getLogger("parking")
HTTP_CODES = {
    400: ("invalid_input", "The request could not be understood."),
    404: ("not_found", "We could not find that."),
    405: ("not_allowed", "That action is not available here."),
    413: ("too_large", "That is too large."),
    415: ("unsupported_media", "That type of content is not accepted."),
}


SITE_TEXT = {
    "closed": "Closed",
    "unknown": "Availability unknown",
    "full": "Full",
    "none_confirmed": "No spaces confirmed",
}
VISITOR = re.compile(r"[A-Za-z0-9_-]{43}")
UPLOAD_LIMIT = 201 * 1024 * 1024
SCAN_LIMIT = 8 * 1024 * 1024  # one picture of a pass
STAFF = re.compile(r"/(api/)?operator(/|$)")
VERSION = Path(__file__).parents[1] / "VERSION.json"


def candidate() -> str:
    """Release and ID of the installed package. A development copy has none."""
    try:
        found = json.loads(VERSION.read_text(encoding="utf-8"))
        return f"{found['release']}, build {found['candidate']}"
    except (OSError, ValueError, KeyError):
        return "development copy"


def create_app(config: Config, now: Callable[[], int] = wall_ms) -> Flask:
    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024
    app.json.sort_keys = False
    clock = clock_for(config.mode)
    program = candidate()
    failed_logins = sec.Limiter(5, 15 * 60_000)
    changes = sec.Limiter(30, 60_000)
    scans = sec.Limiter(240, 60_000)  # a webcam sends a few pictures each second

    def site_text(s: Snapshot) -> str:
        if s.site_status == "available":
            return f"{s.count} {'space' if s.count == 1 else 'spaces'} available"
        return SITE_TEXT[s.site_status]

    app.jinja_env.filters.update(
        plain=plain_name,
        iso=to_iso,
        clock=ist_clock,
        minutes=lambda ms: max(0, ms) // 60_000,
        sitetext=site_text,
        forminput=lambda ms: datetime.fromtimestamp(ms / 1000, IST).strftime("%Y-%m-%dT%H:%M:%S"),
    )

    def from_laptop() -> bool:
        """D-018: both must say "this laptop". A false Host header alone does not help."""
        host = request.host.rsplit(":", 1)[0] if ":" in request.host else request.host
        return on_laptop(host) and on_laptop(request.remote_addr)

    @app.context_processor
    def for_every_page() -> dict:
        """The menus offer the operator login only where it can open."""
        return {"staff_here": from_laptop(), "main_lot": site.MAIN}

    # ---- every request -------------------------------------------------

    @app.before_request
    def prepare() -> None:
        g.config, g.started = config, time.perf_counter()
        g.request_id = f"r-{secrets.token_hex(6)}"
        host = request.host.rsplit(":", 1)[0] if ":" in request.host else request.host
        if host.lower() not in config.allowed_hosts:
            raise ApiError(400, "invalid_input", "This address is not allowed.")
        if STAFF.match(request.path) and not from_laptop():
            raise ApiError(
                403, "laptop_only", "Staff pages open only on the laptop that runs the website."
            )
        if request.endpoint == "add_media":
            request.max_content_length = UPLOAD_LIMIT  # each kind has its own lower limit
        elif request.endpoint == "check_pass_action":
            request.max_content_length = SCAN_LIMIT
            request.max_form_memory_size = SCAN_LIMIT
        given = request.cookies.get(sec.VISITOR_COOKIE, "")
        g.visitor = given if VISITOR.fullmatch(given) else None
        g.operator = request.cookies.get(sec.OPERATOR_COOKIE)

    @app.after_request
    def finish(response: Response) -> Response:
        response.headers["X-Request-Id"] = g.get("request_id", "-")
        # 24 hours after the last visit, so a long stay is not lost.
        if g.get("visitor") and request.endpoint not in ("static", "login_page", "login"):
            cookie(response, sec.VISITOR_COOKIE, g.visitor, 24 * 3600)
        if request.endpoint != "static":
            response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; "
            "base-uri 'none'; form-action 'self'"
        )
        # The route pattern is logged, never the raw address, cookies or form values.
        log.info(
            "%s %s %s %s %.0fms",
            g.get("request_id", "-"),
            request.method if request.method in KNOWN_METHODS else "OTHER",
            request.url_rule.rule if request.url_rule else "(no route)",
            response.status_code,
            (time.perf_counter() - g.get("started", time.perf_counter())) * 1000,
        )
        return response

    @app.teardown_appcontext
    def close(_: BaseException | None) -> None:
        if db := g.pop("db", None):
            db.close()

    # ---- errors --------------------------------------------------------

    def failure(status: int, code: str, message: str, retry_s: int | None = None) -> Response:
        if request.path.startswith("/api/") or request.path in ("/healthz", "/readyz"):
            body = {"code": code, "message": message}
            if retry_s is not None:
                body["retry_after_seconds"] = retry_s
            body["request_id"] = g.get("request_id", "-")
            response = jsonify(error=body)
        else:
            response = Response(problem_page(status, code, message), mimetype="text/html")
        response.status_code = status
        if retry_s is not None:
            response.headers["Retry-After"] = str(retry_s)
        return response

    def problem_page(status: int, code: str, message: str) -> str:
        """The same page with the problem on top, or a plain message page."""
        here = g.pop("page", None)
        if here and status < 500:
            return here(message)
        return render_template(
            "message.html",
            title="Something needs attention",
            message=message,
            mode=config.mode,
            program=program,
            login=code == "login_required",
            again=request.path if request.method == "GET" and status >= 500 else None,
        )

    @app.errorhandler(ApiError)
    def known(error: ApiError) -> Response:
        return failure(error.status, error.code, error.message, error.retry_s)

    @app.errorhandler(HTTPException)
    def http(error: HTTPException) -> Response:
        if isinstance(error.code, int) and 300 <= error.code < 400:
            return error.get_response()
        code, message = HTTP_CODES.get(error.code or 500, ("invalid_input", "Request refused."))
        return failure(error.code or 500, code, message)

    @app.errorhandler(sqlite3.Error)
    @app.errorhandler(DatabaseError)
    @app.errorhandler(ClockError)
    def not_ready(error: Exception) -> Response:
        log.error("%s unavailable: %s", g.get("request_id", "-"), type(error).__name__)
        if isinstance(error, ClockError):  # our own fixed sentences, safe to show
            return failure(503, "unavailable", str(error), 5)
        return failure(503, "unavailable", "The service is not ready. Please try again.", 5)

    @app.errorhandler(Exception)
    def unexpected(error: Exception) -> Response:
        # Type and place only: messages may contain private values.
        last = error.__traceback__
        while last and last.tb_next:
            last = last.tb_next
        place = f"{last.tb_frame.f_code.co_name}:{last.tb_lineno}" if last else "?"
        log.error("%s failed: %s at %s", g.get("request_id", "-"), type(error).__name__, place)
        return failure(500, "server_error", "Something went wrong. Please try again.")

    # ---- guards --------------------------------------------------------

    def check_form_token() -> None:
        """Every change needs a token made for this browser session."""
        session = g.operator or g.visitor
        given = request.headers.get("X-CSRF-Token") or request.form.get("token") or ""
        if not session or not sec.same(given, sec.form_token(config.secret_key, session)):
            raise ApiError(403, "bad_token", "This page is out of date. Reload it and try again.")

    def limited() -> None:
        if wait := changes.take(request.remote_addr or "-", now()):
            raise ApiError(429, "slow_down", "Too many attempts. Please wait.", wait // 1000 + 1)

    def limited_scan() -> None:
        if wait := scans.take(request.remote_addr or "-", now()):
            raise ApiError(429, "slow_down", "Too many pictures. Please wait.", wait // 1000 + 1)

    def operator_only(view: Callable) -> Callable:
        @wraps(view)
        def guarded(*args, **kwargs):
            if not sec.use_operator(database(), g.operator, now()):
                raise ApiError(401, "login_required", "Please log in as operator.")
            if request.method not in ("GET", "HEAD"):
                check_form_token()
            return view(*args, **kwargs)

        return guarded

    def facility(name: str) -> sqlite3.Row:
        row = database().execute("SELECT * FROM facility WHERE id = ?", (name,)).fetchone()
        if row is None:
            raise ApiError(404, "not_found", "We could not find this car park.")
        return row

    def intake_problem(error: IntakeError) -> ApiError:
        status = {"not_found": 404, "too_large": 413, "unsupported_media": 415, "duplicate": 409}
        return ApiError(status.get(error.code, 422), error.code, str(error))

    def cookie(response: Response, name: str, value: str, age_s: int) -> None:
        response.set_cookie(
            name,
            value,
            max_age=age_s,
            httponly=True,
            samesite="Lax",
            secure=config.public_base_url.startswith("https://"),
        )

    # ---- public --------------------------------------------------------

    @app.get("/healthz")
    def health() -> dict:
        return {"status": "ok"}

    @app.get("/readyz")
    def ready() -> Response:
        try:
            database().execute("SELECT 1 FROM facility LIMIT 1").fetchone()
            state = "ok"
        except (sqlite3.Error, DatabaseError):
            state = "failed"
        body = jsonify(
            status="ready" if state == "ok" else "not_ready",
            mode=config.mode,
            checks={"database": state},
        )
        body.status_code = 200 if state == "ok" else 503
        return body

    @app.get("/api/facilities")
    def facilities() -> Response:
        rows = database().execute("SELECT id, name, is_open FROM facility ORDER BY name, id")
        return jsonify(
            mode=config.mode,
            facilities=[
                {"id": r["id"], "name": r["name"], "open": bool(r["is_open"])} for r in rows
            ],
        )

    @app.get("/api/me")
    def me() -> Response:
        """Only this visitor's bookings. A hold past its end is shown as expired."""
        db = database()
        owner = sec.visitor_id(db, g.visitor)
        if owner is None:
            return jsonify(allocations=[], requests=[])
        current = clock.now(db)
        allocations = db.execute(
            "SELECT * FROM allocation WHERE visitor_id = ? AND status IN ('held', 'active')",
            (owner,),
        )
        requests = db.execute(
            "SELECT * FROM advance_request WHERE visitor_id = ? AND status = 'pending' "
            "AND window_end_ms > ? ORDER BY window_start_ms",
            (owner, current),
        )
        return jsonify(
            allocations=[
                {
                    "id": a["id"],
                    "facility": a["facility_id"],
                    "bay": a["bay_id"],
                    "status": "expired"
                    if a["status"] == "held" and current >= a["hold_expires_ms"]
                    else a["status"],
                    "hold_expires": to_iso(a["hold_expires_ms"]),
                    "departure": to_iso(a["departure_ms"]) if a["departure_ms"] else None,
                    "version": a["version"],
                }
                for a in allocations
            ],
            requests=[
                {
                    "id": r["id"],
                    "facility": r["facility_id"],
                    "window_start": to_iso(r["window_start_ms"]),
                    "window_end": to_iso(r["window_end_ms"]),
                    "stay_minutes": r["stay_min"],
                    "status": r["status"],
                }
                for r in requests
            ],
        )

    def current(name: str):
        """The one shared answer used by every page and call."""
        db = database()
        found = snapshot(db, name, clock.now(db))
        if found is None:
            raise ApiError(404, "not_found", "We could not find this car park.")
        return found

    @app.get("/api/f/<name>/availability")
    def availability(name: str) -> Response:
        s = current(name)
        return jsonify(
            facility=s.facility,
            mode=config.mode,
            site_status=s.site_status,
            count=s.count,
            zones=[{"id": z, "count": n} for z, n in s.zones.items()],
            observed_at=to_iso(s.observed_ms) if s.observed_ms is not None else None,
            server_time=to_iso(s.now),
            valid_until=to_iso(s.valid_until_ms) if s.valid_until_ms is not None else None,
            valid_for_seconds=s.valid_for_s,
            last_attempt=s.last_attempt,
            version=s.version,
            bays=[
                {"id": bay, "zone": s.site.bays[bay]["zone"], "status": status, "note": note}
                for bay, (status, note) in s.bays.items()
            ],
        )

    @app.get("/api/f/<name>/route")
    def route(name: str) -> Response:
        s = current(name)
        found = best_route(s.site, s.offerable) if s.offerable else None
        if found is None:
            return jsonify(route=None, reason=s.site_status, valid_for_seconds=s.valid_for_s)
        return jsonify(
            route={
                "bay": found.bay,
                "zone": found.zone,
                "metres": found.metres,
                "path": found.path,
                "points": found.points,
                "steps": found.steps,
            },
            reason=None,
            valid_for_seconds=s.valid_for_s,
        )

    # ---- device ----------------------------------------------------------

    @app.get("/api/device/time")
    def device_time() -> dict:
        return {"now": to_iso(now())}

    @app.post("/api/device/stills")
    def device_still() -> Response:
        """One signed photo from a registered ESP32-CAM. See docs/device.md."""
        if config.mode == "replay":
            raise ApiError(409, "wrong_mode", "Replay does not accept camera images.")
        request.max_content_length = 2 * 1024 * 1024
        body, moment = request.get_data(cache=False), now()
        device = request.headers.get("X-Device-Id", "")
        try:
            seq, captured = sec.check_device(
                config.device_keys,
                device,
                request.headers.get("X-Seq", ""),
                request.headers.get("X-Captured-At", ""),
                request.headers.get("X-Signature", ""),
                body,
                moment,
            )
        except sec.DeviceError as error:
            status = {"bad_signature": 401, "bad_time": 422}.get(error.code, 400)
            raise ApiError(status, error.code, "The image was not accepted.") from error
        db = database()
        row = db.execute("SELECT * FROM device WHERE id = ?", (device,)).fetchone()
        if row is None:
            raise ApiError(401, "bad_signature", "This camera is not registered.")
        same = db.execute(
            "SELECT 1 FROM media WHERE device_id = ? AND sha256 = ? AND original_capture_ms = ?",
            (device, hashlib.sha256(body).hexdigest(), captured),
        ).fetchone()
        if same:
            return jsonify(status="already_received")
        # Take the number first and in one step, so a repeat cannot slip through.
        taken = db.execute(
            "UPDATE device SET last_seq = ?, last_seen_ms = ? WHERE id = ? AND last_seq < ?",
            (seq, moment, device, seq),
        ).rowcount
        if not taken:
            raise ApiError(409, "sequence_reused", "This sequence number was already used.")
        try:
            store_media(
                db,
                config.mode_dir / "media",
                facility=row["facility_id"],
                kind="still",
                source="device",
                stream=io.BytesIO(body),
                capture_ms=captured,
                now=moment,
                device=device,
            )
        except IntakeError as error:
            raise intake_problem(error) from error
        return jsonify(status="accepted"), 202

    # ---- operator session ----------------------------------------------

    @app.get("/operator/login")
    def login_page() -> Response:
        if sec.use_operator(database(), g.operator, now()):
            return redirect(url_for("operator_page"))
        return login_form(200, None)

    def login_form(status: int, problem: str | None) -> Response:
        session = g.visitor or sec.new_token()
        token = sec.form_token(config.secret_key, session)
        page = render_template(
            "operator/login.html", token=token, problem=problem, mode=config.mode, program=program
        )
        response = Response(page, status, mimetype="text/html")
        if not g.visitor:
            cookie(response, sec.VISITOR_COOKIE, session, 24 * 3600)
        if g.operator:
            response.delete_cookie(sec.OPERATOR_COOKIE)  # it has expired
        return response

    @app.post("/operator/login")
    def login() -> Response:
        """Form version for the page."""
        g.operator = None
        check_form_token()
        try:
            token = try_login(request.form.get("passphrase", ""))
        except ApiError as error:
            response = login_form(error.status, error.message)
            if error.retry_s:
                response.headers["Retry-After"] = str(error.retry_s)
            return response
        response = redirect(url_for("operator_page"), 303)
        cookie(response, sec.OPERATOR_COOKIE, token, 12 * 3600)
        return response

    @app.post("/api/operator/login")
    def api_login() -> Response:
        g.operator = None
        check_form_token()
        body = request.get_json()
        if not isinstance(body, dict) or set(body) != {"passphrase"}:
            raise ApiError(400, "invalid_input", "Send only 'passphrase'.")
        if not isinstance(body["passphrase"], str):
            raise ApiError(400, "invalid_input", "'passphrase' must be text.")
        token = try_login(body["passphrase"])
        response = jsonify(status="ok", csrf_token=sec.form_token(config.secret_key, token))
        cookie(response, sec.OPERATOR_COOKIE, token, 12 * 3600)
        return response

    def try_login(passphrase: str) -> str:
        who, moment = request.remote_addr or "-", now()
        # Count first, so parallel guesses cannot pass the limit together.
        if wait := failed_logins.take(who, moment):
            raise ApiError(429, "slow_down", "Too many attempts. Please wait.", wait // 1000 + 1)
        if not check_password_hash(config.operator_passphrase_hash, passphrase[:200]):
            log.warning("%s operator login refused", g.request_id)
            raise ApiError(401, "login_required", "That passphrase is not correct.")
        failed_logins.clear(who)
        return sec.start_operator(database(), moment)

    @app.post("/operator/logout")
    @operator_only
    def logout() -> Response:
        return end_session(redirect(url_for("login_page"), 303))

    @app.post("/api/operator/logout")
    @operator_only
    def api_logout() -> Response:
        return end_session(jsonify(status="ok"))

    def end_session(response: Response) -> Response:
        sec.end_operator(database(), g.operator)
        response.delete_cookie(sec.OPERATOR_COOKIE)
        return response

    # ---- pages -----------------------------------------------------------

    def fields(allowed: set[str]) -> dict:
        """JSON body or form fields. Unknown names are refused."""
        if request.path.startswith("/api/"):
            body = request.get_json()
        else:
            body = {k: v for k, v in request.form.items() if k not in ("token", "key", "from")}
        if not isinstance(body, dict) or not set(body) <= allowed:
            raise ApiError(400, "invalid_input", "The request has fields we do not know.")
        return body

    def visitor_token() -> str:
        """This browser's private value. A new one is sent with the reply."""
        if not g.visitor:
            g.visitor = sec.new_token()
        return g.visitor

    def record(action: str, name: str | None, detail: str | None) -> None:
        database().execute(
            "INSERT INTO audit (at_ms, actor, action, facility_id, detail) "
            "VALUES (?, 'operator', ?, ?, ?)",
            (now(), action, name, detail),
        )

    def page(template: str, moment: int | None, **values) -> str:
        return render_template(template, mode=config.mode, now=moment, program=program, **values)

    web = SimpleNamespace(
        config=config,
        clock=clock,
        now=now,
        current=current,
        facility=facility,
        limited=limited,
        limited_scan=limited_scan,
        operator_only=operator_only,
        check_form_token=check_form_token,
        cookie=cookie,
        intake_problem=intake_problem,
        fields=fields,
        record=record,
        page=page,
        visitor_token=visitor_token,
    )
    pages.register(app, web)
    operate.register(app, web)
    visit.register(app, web)
    site.register(app, web)
    return app


KNOWN_METHODS = ("GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS")
