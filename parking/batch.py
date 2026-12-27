"""Run one analysis and publish all bay results together, or nothing.

capture_ms is the time used for freshness. In replay it is the scenario time, and the
original capture time stays with the media record. started_ms and finished_ms are always
real processing times.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass

from .clock import wall_ms
from .db import write_tx
from .vision import METHOD, Result

FUTURE_MS = 5_000


@dataclass(frozen=True)
class Job:
    facility: str
    media: int
    capture_ms: int
    slot_ms: int
    moment_ms: int = 0  # position inside a clip; 0 for a photo


class JobFailed(Exception):
    """A known problem. The code is saved with the batch."""


class BatchBusy(Exception):
    pass


def slot_of(at_ms: int, interval_min: int) -> int:
    step = interval_min * 60_000
    return at_ms // step * step


def claim(con: sqlite3.Connection, job: Job) -> tuple[int, bool]:
    """Start a batch. Returns its ID and False if this image already has a result.

    Must run inside a write transaction.
    """
    layout = con.execute(
        "SELECT current_layout FROM facility WHERE id = ?", (job.facility,)
    ).fetchone()
    if layout is None or layout[0] is None:
        raise JobFailed("no_layout")
    done = con.execute(
        "SELECT id FROM batch WHERE facility_id = ? AND media_id = ? AND frame_ms = ? "
        "AND layout_id = ? AND method = ? AND status IN ('published', 'superseded')",
        (job.facility, job.media, job.moment_ms, layout[0], METHOD),
    ).fetchone()
    if done:
        return done["id"], False
    try:
        number = con.execute(
            "INSERT INTO batch (facility_id, layout_id, media_id, slot_ms, capture_ms, frame_ms, "
            "started_ms, status, method) VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?)",
            (
                job.facility,
                layout[0],
                job.media,
                job.slot_ms,
                job.capture_ms,
                job.moment_ms,
                wall_ms(),
                METHOD,
            ),
        ).lastrowid
    except sqlite3.IntegrityError as error:
        raise BatchBusy from error
    return number, True


def record_failure(con: sqlite3.Connection, facility: str, slot_ms: int, reason: str) -> None:
    """A run that could not start, such as a missed interval. Inside a write transaction."""
    layout = con.execute("SELECT current_layout FROM facility WHERE id = ?", (facility,)).fetchone()
    con.execute(
        "INSERT INTO batch (facility_id, layout_id, slot_ms, started_ms, finished_ms, status, "
        "reason, method) VALUES (?, ?, ?, ?, ?, 'failed', ?, ?)",
        (facility, layout[0], slot_ms, wall_ms(), wall_ms(), reason, METHOD),
    )
    con.execute("UPDATE facility SET version = version + 1 WHERE id = ?", (facility,))


def fail(con: sqlite3.Connection, batch: int, reason: str) -> None:
    with write_tx(con):
        changed = con.execute(
            "UPDATE batch SET status = 'failed', reason = ?, finished_ms = ? "
            "WHERE id = ? AND status = 'running'",
            (reason, wall_ms(), batch),
        ).rowcount
        if changed:
            con.execute(
                "UPDATE facility SET version = version + 1 WHERE id = "
                "(SELECT facility_id FROM batch WHERE id = ?)",
                (batch,),
            )


def publish(
    con: sqlite3.Connection, batch: int, result: Result, capture_ms: int, now: Callable[[], int]
) -> str:
    """Save every bay result in one transaction. Returns published or superseded."""
    with write_tx(con):
        row = con.execute(
            "SELECT b.*, f.current_layout, f.current_batch, c.capture_ms AS current_capture "
            "FROM batch b JOIN facility f ON f.id = b.facility_id "
            "LEFT JOIN batch c ON c.id = f.current_batch WHERE b.id = ?",
            (batch,),
        ).fetchone()
        if row["status"] != "running":
            raise JobFailed("interrupted")  # another worker already closed this run
        if row["layout_id"] != row["current_layout"]:
            raise JobFailed("layout_changed")
        if capture_ms > now() + FUTURE_MS:
            raise JobFailed("future_image")
        expected = {
            r[0]
            for r in con.execute(
                "SELECT bay_id FROM bay_shape WHERE layout_id = ?", (row["layout_id"],)
            )
        }
        if set(result.bays) != expected:
            raise JobFailed("incomplete_result")
        con.executemany(
            "INSERT INTO observation VALUES (?, ?, ?, ?, ?, ?)",
            [
                (row["facility_id"], batch, bay, r.state, r.score, r.reason)
                for bay, r in result.bays.items()
            ],
        )
        newer = row["current_capture"] is None or capture_ms > row["current_capture"]
        status = "published" if newer else "superseded"
        con.execute(
            "UPDATE batch SET status = ?, capture_ms = ?, finished_ms = ? WHERE id = ?",
            (status, capture_ms, wall_ms(), batch),
        )
        if newer:
            _close_forgotten(con, row["facility_id"], row["current_batch"], batch)
            con.execute(
                "UPDATE facility SET current_batch = ?, version = version + 1 WHERE id = ?",
                (batch, row["facility_id"]),
            )
    return status


def _close_forgotten(
    con: sqlite3.Connection, facility: str, before: int | None, batch: int
) -> None:
    """End a stay after two images in a row, both taken after departure, show it empty."""
    con.execute(
        "UPDATE allocation SET status = 'closed_by_camera', version = version + 1, "
        "ended_ms = (SELECT capture_ms FROM batch WHERE id = :new) "
        "WHERE facility_id = :site AND status = 'active' AND 2 = ("
        "SELECT count(*) FROM observation o JOIN batch b ON b.id = o.batch_id "
        "WHERE o.batch_id IN (:old, :new) AND o.bay_id = allocation.bay_id "
        "AND o.state = 'vacant' AND b.capture_ms > allocation.departure_ms)",
        {"site": facility, "old": before, "new": batch},
    )


def recover(con: sqlite3.Connection) -> int:
    """Close runs that a stopped worker left open. Only the worker holding the lease calls this."""
    with write_tx(con):
        return con.execute(
            "UPDATE batch SET status = 'failed', reason = 'interrupted', finished_ms = ? "
            "WHERE status = 'running'",
            (wall_ms(),),
        ).rowcount
