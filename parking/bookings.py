"""Holds, stays and advance requests (docs/allocation.md).

Every function here runs inside one write transaction, so two phones cannot get one bay.
Time never frees a bay: a newer image must show it empty.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import sqlite3
from collections.abc import Callable

from . import security as sec
from .availability import TAKEN, Snapshot, snapshot
from .clock import in_period, ist_clock, to_iso
from .common import ApiError
from .db import write_tx
from .route import Route, best_route

MIN = 60_000
HOLD_MS = 5 * MIN
REPORT_MS = 5 * MIN
STAY = (15, 240)
EXTEND = (5, 120)
MAX_STAY = 360
HOLDS_PER_HOUR = 6
MAX_REQUESTS = 3
WINDOW_MS = 30 * MIN
EARLY_MS = 5 * MIN
AHEAD_MS = (15 * MIN, 24 * 60 * MIN)


def expire_lapsed(con: sqlite3.Connection, now: int) -> None:
    """Record holds and requests that have ended. Reads already treat them as ended."""
    ended = con.execute(
        "SELECT id, facility_id, bay_id, hold_expires_ms FROM allocation "
        "WHERE status = 'held' AND hold_expires_ms <= ?",
        (now,),
    ).fetchall()
    for row in ended:
        con.execute(
            "UPDATE allocation SET status = 'expired', ended_ms = hold_expires_ms, "
            "version = version + 1 WHERE id = ?",
            (row["id"],),
        )
        _recheck(con, row["facility_id"], row["bay_id"], row["hold_expires_ms"])
    con.execute(
        "UPDATE advance_request SET status = 'lapsed' WHERE status = 'pending' "
        "AND window_end_ms <= ?",
        (now,),
    )


def _recheck(con: sqlite3.Connection, facility: str, bay: str, after: int) -> None:
    """Only an image taken after this moment can make the bay available."""
    con.execute(
        "UPDATE bay_state SET recheck_after_ms = MAX(COALESCE(recheck_after_ms, 0), ?) "
        "WHERE facility_id = ? AND bay_id = ?",
        (after, facility, bay),
    )
    con.execute("UPDATE facility SET version = version + 1 WHERE id = ?", (facility,))


def once(
    con: sqlite3.Connection,
    token: str,
    key: str,
    details: dict,
    now: int,
    action: Callable[[int], tuple[int, dict]],
) -> tuple[int, dict]:
    """Run an action once per key. A repeat returns the first answer. Errors change nothing."""
    body = hashlib.sha256(json.dumps(details, sort_keys=True).encode()).hexdigest()
    with write_tx(con):
        expire_lapsed(con, now)
        con.execute(
            "INSERT INTO visitor (cookie_hash, created_ms) VALUES (?, ?) "
            "ON CONFLICT (cookie_hash) DO NOTHING",
            (sec.digest(token), now),
        )
        visitor = sec.visitor_id(con, token)
        earlier = con.execute(
            "SELECT * FROM idempotency WHERE visitor_id = ? AND key = ?", (visitor, key)
        ).fetchone()
        if earlier:
            if earlier["body_hash"] != body:
                raise ApiError(409, "key_reused", "This request changed. Please start again.")
            return earlier["http_status"], json.loads(earlier["response_json"])
        status, answer = action(visitor)
        con.execute(
            "INSERT INTO idempotency VALUES (?, ?, ?, ?, ?, ?)",
            (visitor, key, body, status, json.dumps(answer), now),
        )
    return status, answer


# ---- holds -----------------------------------------------------------------


def _no_space(s: Snapshot, seen: int | None) -> ApiError:
    start = "No space is confirmed right now."
    if seen is not None and seen != s.version:
        start = "That space was just taken. No other space is confirmed."
    if s.site_status == "unknown":
        start = "Availability is unknown right now."
    due = None if s.observed_ms is None else s.observed_ms + s.interval_min * MIN
    if due is None or due <= s.now:
        return ApiError(409, "no_space", f"{start} Try again after the next image.", 60)
    when = ist_clock(due, s.now)
    return ApiError(
        409,
        "no_space",
        f"{start} Try again after the next image, due about {when}.",
        (due - s.now) // 1000 + 1,
    )


def _open_site(con: sqlite3.Connection, facility: str, now: int) -> Snapshot:
    s = snapshot(con, facility, now)
    if s is None:
        raise ApiError(404, "not_found", "We could not find this car park.")
    if s.site_status == "closed":
        raise ApiError(409, "site_closed", "This car park is not taking requests now.")
    return s


def _too_many(con: sqlite3.Connection, visitor: int, now: int) -> bool:
    count = con.execute(
        "SELECT count(*) FROM allocation WHERE visitor_id = ? AND held_ms > ?",
        (visitor, now - 60 * MIN),
    ).fetchone()[0]
    return count >= HOLDS_PER_HOUR


def _insert_hold(
    con: sqlite3.Connection, visitor: int, facility: str, bay: str, stay: int, now: int
) -> str:
    name = secrets.token_urlsafe(9)
    con.execute(
        "INSERT INTO allocation (id, facility_id, bay_id, visitor_id, status, stay_min, held_ms, "
        "hold_expires_ms) VALUES (?, ?, ?, ?, 'held', ?, ?, ?)",
        (name, facility, bay, visitor, stay, now, now + HOLD_MS),
    )
    con.execute("UPDATE facility SET version = version + 1 WHERE id = ?", (facility,))
    return name


def _held(name: str, route: Route, now: int, first: str = "") -> dict:
    until = now + HOLD_MS
    return {
        "allocation": name,
        "bay": route.bay,
        "zone": route.zone,
        "status": "held",
        "hold_expires": to_iso(until),
        "version": 1,
        "route": {"path": route.path, "metres": route.metres, "steps": route.steps},
        "message": f"{first}{route.bay} is held for you in this app until {ist_clock(until, now)}. "
        "Another car can still park there.",
    }


def hold(
    con: sqlite3.Connection,
    visitor: int,
    facility: str,
    stay: int,
    now: int,
    seen: int | None = None,
    bay: str | None = None,
) -> tuple[int, dict]:
    """Hold the named bay, or the nearest one if none is named (D-016). Never another one."""
    s = _open_site(con, facility, now)
    if con.execute(
        "SELECT 1 FROM allocation WHERE visitor_id = ? AND status IN ('held', 'active')",
        (visitor,),
    ).fetchone():
        raise ApiError(409, "already_active", "You already have a bay. Open My booking.")
    if bay is not None and (s.site is None or bay not in s.site.bays):
        raise ApiError(404, "not_found", "We could not find that bay.")
    route = best_route(s.site, s.offerable) if s.offerable else None
    if route is None:
        raise _no_space(s, seen)
    if bay is not None:
        if bay not in s.offerable:
            why = "was just taken" if s.bays[bay][0] in TAKEN else "cannot be offered now"
            raise ApiError(409, "bay_taken", f"{bay} {why}. Choose another bay.")
        route = best_route(s.site, [bay])
    if _too_many(con, visitor, now):
        raise ApiError(429, "slow_down", "You have made many holds. Try again later.", 600)
    changed = seen is not None and seen != s.version
    name = _insert_hold(con, visitor, facility, route.bay, stay, now)
    answer = _held(name, route, now, "Availability changed. " if changed else "")
    return 201, answer | {"changed_since_seen": changed}


def _own(con: sqlite3.Connection, visitor: int, name: str) -> sqlite3.Row:
    row = con.execute(
        "SELECT * FROM allocation WHERE id = ? AND visitor_id = ?", (name, visitor)
    ).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "We could not find that booking.")
    return row


def _state(row: sqlite3.Row, **changes) -> dict:
    """Short public description of one booking."""
    data = dict(row) | changes
    return {
        "allocation": data["id"],
        "bay": data["bay_id"],
        "status": data["status"],
        "departure": to_iso(data["departure_ms"]) if data["departure_ms"] else None,
        "version": data["version"],
    }


def _hold_ended(row: sqlite3.Row, now: int) -> ApiError:
    when = ist_clock(row["hold_expires_ms"], now)
    return ApiError(410, "expired", f"Your hold ended at {when}. Request a space again.")


def _change(con: sqlite3.Connection, row: sqlite3.Row, **changes) -> dict:
    changes["version"] = row["version"] + 1
    names = ", ".join(f"{k} = ?" for k in changes)  # fixed names from this file
    con.execute(f"UPDATE allocation SET {names} WHERE id = ?", (*changes.values(), row["id"]))  # noqa: S608
    return _state(row, **changes)


def _same_version(row: sqlite3.Row, expected: int) -> None:
    if row["version"] != expected:
        raise ApiError(409, "version_changed", "Your stay already changed. Check the new time.")


def _arrive(con: sqlite3.Connection, row: sqlite3.Row, now: int) -> dict:
    """Start the stay of a hold that still counts."""
    if row["status"] == "expired":
        raise _hold_ended(row, now)
    if row["status"] != "held":
        raise ApiError(409, "wrong_state", "This booking is not waiting for arrival.")
    leaves = now + row["stay_min"] * MIN
    answer = _change(con, row, status="active", checked_in_ms=now, departure_ms=leaves)
    con.execute("UPDATE facility SET version = version + 1 WHERE id = ?", (row["facility_id"],))
    answer["message"] = f"Your stay is set to end at {ist_clock(leaves, now)}."
    return answer


def check_in(
    con: sqlite3.Connection, visitor: int, name: str, expected: int, now: int
) -> tuple[int, dict]:
    row = _own(con, visitor, name)
    if row["status"] == "held":
        _same_version(row, expected)
    return 200, _arrive(con, row, now)


def extend(
    con: sqlite3.Connection, visitor: int, name: str, minutes: int, expected: int, now: int
) -> tuple[int, dict]:
    row = _own(con, visitor, name)
    if row["status"] != "active":
        raise ApiError(409, "wrong_state", "Only a current stay can be extended.")
    _same_version(row, expected)
    if row["stay_min"] + minutes > MAX_STAY:
        left = MAX_STAY - row["stay_min"]
        raise ApiError(
            400,
            "invalid_input",
            f"A stay can be {MAX_STAY} minutes at most. You can add {left} more."
            if left >= EXTEND[0]
            else f"A stay can be {MAX_STAY} minutes at most. It cannot be extended again.",
        )
    leaves = row["departure_ms"] + minutes * MIN
    if leaves <= now:
        need = (now - row["departure_ms"]) // MIN + 1
        raise ApiError(400, "invalid_input", f"Your time ended earlier. Add more than {need - 1}.")
    answer = _change(con, row, departure_ms=leaves, stay_min=row["stay_min"] + minutes)
    con.execute("UPDATE facility SET version = version + 1 WHERE id = ?", (row["facility_id"],))
    answer["message"] = f"Your stay is now set to end at {ist_clock(leaves, now)}."
    return 200, answer


def _finish(con: sqlite3.Connection, row: sqlite3.Row, status: str, now: int) -> dict:
    answer = _change(con, row, status=status, ended_ms=now)
    _recheck(con, row["facility_id"], row["bay_id"], now)
    return answer


def release(con: sqlite3.Connection, visitor: int, name: str, now: int) -> tuple[int, dict]:
    row = _own(con, visitor, name)
    if row["status"] == "released":
        return 200, _state(row)
    if row["status"] != "active":
        raise ApiError(409, "wrong_state", "There is no current stay to end.")
    answer = _finish(con, row, "released", now)
    bay = row["bay_id"]
    answer["message"] = f"{bay} will be offered again after a new image shows it empty."
    return 200, answer


def cancel(con: sqlite3.Connection, visitor: int, name: str, now: int) -> tuple[int, dict]:
    row = _own(con, visitor, name)
    if row["status"] == "cancelled":
        return 200, _state(row)
    if row["status"] == "expired":
        raise _hold_ended(row, now)
    if row["status"] != "held":
        raise ApiError(409, "wrong_state", "Only a hold can be cancelled.")
    return 200, _finish(con, row, "cancelled", now)


def taken(con: sqlite3.Connection, visitor: int, name: str, now: int) -> tuple[int, dict]:
    """The visitor found another car in the bay. Move them, or end the hold honestly."""
    row = _own(con, visitor, name)
    if row["status"] == "expired":
        raise _hold_ended(row, now)
    arrived = row["checked_in_ms"]
    if row["status"] != "held" and not (
        row["status"] == "active" and in_period(now, arrived, arrived + REPORT_MS)
    ):
        raise ApiError(409, "wrong_state", "A bay can be reported only while you are arriving.")
    _finish(con, row, "ended", now)  # also stops the reported bay from being offered back
    s = snapshot(con, row["facility_id"], now)
    route = None
    if s.offerable and not _too_many(con, visitor, now):
        route = best_route(s.site, s.offerable, start=s.site.bays[row["bay_id"]]["node"])
    if route is None:
        return 200, {
            "bay": None,
            "status": "ended",
            "message": "No other space is confirmed. Leave by the exit arrow or ask staff.",
        }
    con.execute("UPDATE allocation SET status = 'moved' WHERE id = ?", (row["id"],))
    stay = min(row["stay_min"], STAY[1])
    new = _insert_hold(con, visitor, row["facility_id"], route.bay, stay, now)
    return 200, _held(new, route, now, f"{row['bay_id']} is taken. Go to {route.bay}. ")


def check_in_by_operator(con: sqlite3.Connection, name: str, now: int) -> sqlite3.Row:
    """Staff confirm an arrival at the entrance (D-019). The same rules as for the visitor."""
    with write_tx(con):
        expire_lapsed(con, now)
        row = con.execute("SELECT * FROM allocation WHERE id = ?", (name,)).fetchone()
        if row is None:
            raise ApiError(404, "not_found", "We could not find that booking.")
        _arrive(con, row, now)
        con.execute("INSERT OR IGNORE INTO pass_check VALUES (?, ?)", (name, now))
    return row


def end_by_operator(con: sqlite3.Connection, name: str, now: int) -> sqlite3.Row:
    with write_tx(con):
        expire_lapsed(con, now)
        row = con.execute("SELECT * FROM allocation WHERE id = ?", (name,)).fetchone()
        if row is None:
            raise ApiError(404, "not_found", "We could not find that booking.")
        if row["status"] not in ("held", "active"):
            raise ApiError(409, "wrong_state", "That booking has already ended.")
        _finish(con, row, "ended", now)
    return row


# ---- advance requests --------------------------------------------------------


def request_code(secret: str, name: str) -> str:
    """The code is worked out again when needed, so it is never stored."""
    data = hmac.new(secret.encode(), f"code:{name}".encode(), hashlib.sha256).digest()
    return "".join(sec.CODE_LETTERS[b % 32] for b in data[: sec.CODE_LENGTH])


def ask_ahead(
    con: sqlite3.Connection,
    visitor: int,
    facility: str,
    start: int,
    stay: int,
    now: int,
    secret: str,
) -> tuple[int, dict]:
    """Save a plan to come. It never keeps a bay."""
    _open_site(con, facility, now)
    if not now + AHEAD_MS[0] <= start <= now + AHEAD_MS[1]:
        raise ApiError(
            400, "invalid_input", "'window_start' must be 15 minutes to 24 hours from now."
        )
    count = con.execute(
        "SELECT count(*) FROM advance_request WHERE visitor_id = ? AND status = 'pending'",
        (visitor,),
    ).fetchone()[0]
    if count >= MAX_REQUESTS:
        raise ApiError(409, "already_active", "You already have three requests. Cancel one first.")
    name = secrets.token_urlsafe(9)
    con.execute(
        "INSERT INTO advance_request (id, facility_id, visitor_id, code_hash, window_start_ms, "
        "window_end_ms, stay_min, status, created_ms) VALUES (?, ?, ?, ?, ?, ?, ?, 'pending', ?)",
        (
            name,
            facility,
            visitor,
            sec.digest(request_code(secret, name)),
            start,
            start + WINDOW_MS,
            stay,
            now,
        ),
    )
    return 201, {
        "request": name,
        "facility": facility,
        "window_start": to_iso(start),
        "window_end": to_iso(start + WINDOW_MS),
        "stay_minutes": stay,
        "status": "pending",
        "message": "Request received. This does not reserve a space. We check when you arrive.",
    }


def _own_request(con: sqlite3.Connection, visitor: int, name: str) -> sqlite3.Row:
    row = con.execute(
        "SELECT * FROM advance_request WHERE id = ? AND visitor_id = ?", (name, visitor)
    ).fetchone()
    if row is None:
        raise ApiError(404, "not_found", "We could not find that request.")
    return row


def _window_over(row: sqlite3.Row, now: int) -> ApiError:
    when = ist_clock(row["window_end_ms"], now)
    return ApiError(410, "expired", f"Your arrival time ended at {when}. Send a new request.")


def cancel_request(con: sqlite3.Connection, visitor: int, name: str, now: int) -> tuple[int, dict]:
    row = _own_request(con, visitor, name)
    if row["status"] == "lapsed":
        raise _window_over(row, now)
    if row["status"] == "used":
        raise ApiError(409, "wrong_state", "This request was already used.")
    con.execute("UPDATE advance_request SET status = 'cancelled' WHERE id = ?", (name,))
    return 200, {"request": name, "status": "cancelled"}


def redeem(con: sqlite3.Connection, visitor: int, name: str, now: int) -> tuple[int, dict]:
    """Turn a request into a hold through the same rule as everyone else."""
    row = _own_request(con, visitor, name)
    if row["status"] == "lapsed":
        raise _window_over(row, now)
    if row["status"] != "pending":
        raise ApiError(409, "wrong_state", "This request was already used or cancelled.")
    if now < row["window_start_ms"] - EARLY_MS:
        when = ist_clock(row["window_start_ms"] - EARLY_MS, now)
        raise ApiError(409, "outside_window", f"You can use this request from {when}.")
    status, answer = hold(con, visitor, row["facility_id"], row["stay_min"], now)
    con.execute(
        "UPDATE advance_request SET status = 'used', allocation_id = ? WHERE id = ?",
        (answer["allocation"], name),
    )
    return status, answer


def recover(con: sqlite3.Connection, token: str, code: str, now: int) -> str:
    """Link a request to this browser. The first browser can no longer manage it."""
    with write_tx(con):
        expire_lapsed(con, now)
        row = con.execute(
            "SELECT * FROM advance_request WHERE code_hash = ?", (sec.digest(code),)
        ).fetchone()
        if row is None:
            raise ApiError(404, "not_found", "That code was not found.")
        if row["status"] == "lapsed":
            raise _window_over(row, now)
        if row["status"] != "pending":
            raise ApiError(409, "wrong_state", "This request was already used or cancelled.")
        con.execute(
            "INSERT INTO visitor (cookie_hash, created_ms) VALUES (?, ?) "
            "ON CONFLICT (cookie_hash) DO NOTHING",
            (sec.digest(token), now),
        )
        con.execute(
            "UPDATE advance_request SET visitor_id = ? WHERE id = ?",
            (sec.visitor_id(con, token), row["id"]),
        )
    return row["id"]
