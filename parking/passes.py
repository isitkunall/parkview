"""Booking passes (D-017). A pass proves that a booking exists. It cannot change one."""

from __future__ import annotations

import hashlib
import hmac
import io
import re
import sqlite3
from dataclasses import dataclass

import segno

from . import security as sec
from .db import write_tx

LENGTH = 8
NEWEST = 5_000  # more bookings than any demonstration makes


@dataclass(frozen=True)
class PassResult:
    state: str  # valid, already_checked, expired, cancelled, moved, ended, unknown
    allocation: sqlite3.Row | None = None
    checked_ms: int | None = None


def pass_code(secret: str, allocation: str) -> str:
    """Worked out again when needed, so it is never stored."""
    data = hmac.new(secret.encode(), f"pass:{allocation}".encode(), hashlib.sha256).digest()
    return "".join(sec.CODE_LETTERS[b % 32] for b in data[:LENGTH])


def show_code(code: str) -> str:
    return f"{code[:4]}-{code[4:]}"


def read_code(text: str) -> str | None:
    """The code from typed text or from a scanned link. None if it cannot be one."""
    last = text.strip().rstrip("/").rsplit("/", 1)[-1] if len(text) <= 200 else ""
    code = re.sub(r"[\s-]", "", last).upper()
    good = len(code) == LENGTH and all(c in sec.CODE_LETTERS for c in code)
    return code if good else None


def find_pass(con: sqlite3.Connection, secret: str, code: str, now: int) -> PassResult:
    for row in con.execute(
        "SELECT a.*, p.first_checked_ms FROM allocation a "
        "LEFT JOIN pass_check p ON p.allocation_id = a.id ORDER BY a.rowid DESC LIMIT ?",
        (NEWEST,),
    ):
        if sec.same(pass_code(secret, row["id"]), code):
            break
    else:
        return PassResult("unknown")
    status, checked = row["status"], row["first_checked_ms"]
    if status == "held" and now >= row["hold_expires_ms"]:
        status = "expired"
    if status in ("held", "active"):
        return PassResult("already_checked" if checked else "valid", row, checked)
    return PassResult(
        status if status in ("expired", "cancelled", "moved") else "ended", row, checked
    )


def check_pass(con: sqlite3.Connection, secret: str, code: str, now: int) -> PassResult:
    """Staff check. The first valid check is recorded, so a second one is noticed."""
    with write_tx(con):
        found = find_pass(con, secret, code, now)
        if found.state == "valid":
            con.execute("INSERT INTO pass_check VALUES (?, ?)", (found.allocation["id"], now))
    return found


def qr_picture(text: str, css: str) -> str:
    """A QR as SVG inside the page, so it stays sharp and works without a connection."""
    out = io.BytesIO()
    segno.make(text, error="m", micro=False).save(
        out, kind="svg", border=4, xmldecl=False, svgns=True, svgclass=css, omitsize=True,
        lineclass=None, title="QR code", dark="#000", light=None,
    )  # fmt: skip
    return out.getvalue().decode()
