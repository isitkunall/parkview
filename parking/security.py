"""Visitor, operator and device checks. Secrets are compared safely and stored only as hashes."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import sqlite3
import threading
from collections import defaultdict, deque
from dataclasses import dataclass

from .clock import from_iso
from .db import write_tx

OPERATOR_IDLE_MS = 30 * 60_000
VISITOR_COOKIE = "pv"
OPERATOR_COOKIE = "op"
CODE_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # 32 symbols, no I, O, 0 or 1
CODE_LENGTH = 10
DEVICE_FUTURE_MS = 5_000
DEVICE_OLD_MS = 10 * 60_000


def new_token() -> str:
    return secrets.token_urlsafe(32)


def new_code() -> str:
    return "".join(secrets.choice(CODE_LETTERS) for _ in range(CODE_LENGTH))


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def form_token(secret: str, session: str) -> str:
    """Form token tied to one browser session."""
    return hmac.new(secret.encode(), f"form:{session}".encode(), hashlib.sha256).hexdigest()


def same(left: str, right: str) -> bool:
    return hmac.compare_digest(left.encode(), right.encode())


class Limiter:
    """Counts recent events per key, in memory. Enough for one local server process."""

    def __init__(self, limit: int, window_ms: int, max_keys: int = 5_000) -> None:
        self.limit, self.window_ms, self.max_keys = limit, window_ms, max_keys
        self._events: dict[str, deque[int]] = defaultdict(deque)
        self._lock = threading.Lock()

    def _recent(self, key: str, now: int) -> deque[int]:
        events = self._events[key]
        while events and events[0] <= now - self.window_ms:
            events.popleft()
        return events

    def wait_ms(self, key: str, now: int) -> int:
        """0 if allowed, otherwise the time to wait."""
        with self._lock:
            events = self._recent(key, now)
            wait = events[0] + self.window_ms - now if len(events) >= self.limit else 0
            if not events:
                del self._events[key]
            return wait

    def add(self, key: str, now: int) -> None:
        with self._lock:
            if len(self._events) >= self.max_keys:
                for old in [k for k in self._events if not self._recent(k, now)]:
                    del self._events[old]
            self._recent(key, now).append(now)

    def take(self, key: str, now: int) -> int:
        """Check and count in one step, so parallel requests cannot slip through."""
        with self._lock:
            if len(self._events) >= self.max_keys:
                for old in [k for k in self._events if not self._recent(k, now)]:
                    del self._events[old]
            events = self._recent(key, now)
            if len(events) >= self.limit:
                return events[0] + self.window_ms - now
            events.append(now)
            return 0

    def clear(self, key: str) -> None:
        with self._lock:
            self._events.pop(key, None)


def start_operator(con: sqlite3.Connection, now: int) -> str:
    token = new_token()
    with write_tx(con):
        con.execute(
            "DELETE FROM operator_session WHERE last_used_ms <= ?", (now - OPERATOR_IDLE_MS,)
        )
        con.execute("INSERT INTO operator_session VALUES (?, ?, ?)", (digest(token), now, now))
        con.execute(
            "INSERT INTO audit (at_ms, actor, action) VALUES (?, 'operator', 'login')", (now,)
        )
    return token


def use_operator(con: sqlite3.Connection, token: str | None, now: int) -> bool:
    """True if the session is valid. Also extends its idle time."""
    if not token:
        return False
    changed = con.execute(
        "UPDATE operator_session SET last_used_ms = MAX(last_used_ms, ?) "
        "WHERE token_hash = ? AND last_used_ms > ?",
        (now, digest(token), now - OPERATOR_IDLE_MS),
    )
    return changed.rowcount == 1


def end_operator(con: sqlite3.Connection, token: str) -> None:
    con.execute("DELETE FROM operator_session WHERE token_hash = ?", (digest(token),))


def visitor_id(con: sqlite3.Connection, token: str | None) -> int | None:
    if not token:
        return None
    row = con.execute("SELECT id FROM visitor WHERE cookie_hash = ?", (digest(token),)).fetchone()
    return row["id"] if row else None


def owned_allocation(
    con: sqlite3.Connection, allocation: str, token: str | None
) -> sqlite3.Row | None:
    """The booking, only if this visitor owns it. Otherwise None, as if it did not exist."""
    owner = visitor_id(con, token)
    if owner is None:
        return None
    return con.execute(
        "SELECT * FROM allocation WHERE id = ? AND visitor_id = ?", (allocation, owner)
    ).fetchone()


@dataclass(frozen=True)
class DeviceError(Exception):
    code: str


def device_signature(key: str, device: str, seq: str, captured_at: str, body: bytes) -> str:
    message = "\n".join((device, seq, captured_at, hashlib.sha256(body).hexdigest()))
    return hmac.new(key.encode(), message.encode(), hashlib.sha256).hexdigest()


def check_device(
    keys: dict[str, str],
    device: str,
    seq: str,
    captured_at: str,
    signature: str,
    body: bytes,
    now: int,
) -> tuple[int, int]:
    """Return sequence and capture time if the image is genuine and timely.

    Repeated sequence numbers are checked against the database when the image is stored.
    """
    key = keys.get(device)
    expected = device_signature(key or "unknown", device, seq, captured_at, body)
    if not same(expected, signature) or key is None:
        raise DeviceError("bad_signature")
    if not (seq.isascii() and seq.isdigit() and len(seq) <= 15):
        raise DeviceError("invalid_input")
    try:
        captured = from_iso(captured_at)
    except (ValueError, OverflowError):
        raise DeviceError("bad_time") from None
    if captured > now + DEVICE_FUTURE_MS or captured < now - DEVICE_OLD_MS:
        raise DeviceError("bad_time")
    return int(seq), captured
