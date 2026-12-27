"""Time for parking rules. Live time comes from the laptop, replay time from the operator.

All stored times are whole milliseconds UTC. Screens show Indian time.
Login sessions and logs always use real time, never replay time.
"""

from __future__ import annotations

import sqlite3
import time
from collections.abc import Callable
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from .db import get_meta, set_meta, write_tx

IST = ZoneInfo("Asia/Kolkata")
BACKWARDS_LIMIT_MS = 5_000
SAVE_EVERY_MS = 1_000


class ClockError(Exception):
    """Time cannot be trusted or changed in this way."""


def wall_ms() -> int:
    return time.time_ns() // 1_000_000


def in_period(now: int, start: int, end: int) -> bool:
    """A period includes its start and excludes its end."""
    return start <= now < end


def to_iso(ms: int) -> str:
    text = datetime.fromtimestamp(ms / 1000, UTC).isoformat(timespec="milliseconds")
    return text.replace("+00:00", "Z").replace(".000Z", "Z")


def from_iso(text: str) -> int:
    moment = datetime.fromisoformat(text)
    if moment.tzinfo is None:
        raise ValueError("The time needs a time zone.")
    return round(moment.timestamp() * 1000)


def to_ist(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, IST).strftime("%d %b %Y, %H:%M:%S IST")


def ist_clock(ms: int, now: int | None = None) -> str:
    """Short time for screens. The date is added when it is not today."""
    moment = datetime.fromtimestamp(ms / 1000, IST)
    same_day = now is not None and moment.date() == datetime.fromtimestamp(now / 1000, IST).date()
    return moment.strftime("%H:%M" if same_day else "%d %b %Y, %H:%M")


class LiveClock:
    """Real time. Remembers the latest time seen, also across restarts."""

    simulated = False

    def __init__(self, source: Callable[[], int] = wall_ms) -> None:
        self._source = source

    def now(self, con: sqlite3.Connection) -> int:
        now = self._source()
        seen = int(get_meta(con, "latest_time_ms") or 0)
        if now < seen - BACKWARDS_LIMIT_MS:
            raise ClockError("The laptop clock moved backwards. Correct it before continuing.")
        if now >= seen + SAVE_EVERY_MS:
            # One statement is atomic; MAX keeps a slower request from moving it back.
            con.execute(
                "INSERT INTO meta (key, value) VALUES ('latest_time_ms', ?) ON CONFLICT (key) "
                "DO UPDATE SET value = "
                "MAX(CAST(value AS INTEGER), CAST(excluded.value AS INTEGER))",
                (str(now),),
            )
        return now


class ReplayClock:
    """Simulated time kept in a replay or test database. Moves only when told to."""

    simulated = True

    @staticmethod
    def _guard(con: sqlite3.Connection) -> None:
        if get_meta(con, "mode") not in ("replay", "test"):
            raise ClockError("Simulated time is not allowed in live mode.")

    def start(self, con: sqlite3.Connection, at_ms: int) -> None:
        self._guard(con)
        with write_tx(con):
            set_meta(con, "replay_start_ms", str(at_ms))
            set_meta(con, "replay_now_ms", str(at_ms))

    def now(self, con: sqlite3.Connection) -> int:
        self._guard(con)
        value = get_meta(con, "replay_now_ms")
        if value is None:
            raise ClockError("The replay clock has not been started.")
        return int(value)

    def advance(self, con: sqlite3.Connection, by_ms: int) -> int:
        if by_ms <= 0:
            raise ClockError("Replay time can only move forwards.")
        with write_tx(con):
            value = self.now(con) + by_ms
            set_meta(con, "replay_now_ms", str(value))
        return value

    def reset(self, con: sqlite3.Connection) -> int:
        """Only the clock. Replay data is reset separately."""
        self._guard(con)
        with write_tx(con):
            start = get_meta(con, "replay_start_ms")
            if start is None:
                raise ClockError("The replay clock has not been started.")
            set_meta(con, "replay_now_ms", start)
        return int(start)


def clock_for(mode: str) -> LiveClock | ReplayClock:
    return LiveClock() if mode == "live" else ReplayClock()
