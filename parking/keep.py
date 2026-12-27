"""Deleting old data, backups, restore and a clean export. Rules are in docs/privacy.md."""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import sqlite3
import time
from contextlib import closing
from datetime import datetime
from pathlib import Path

from .clock import ClockError, clock_for, to_iso, wall_ms
from .config import Config
from .db import DatabaseError, connect, migrate, write_tx
from .security import OPERATOR_IDLE_MS

DAY_MS = 24 * 3_600_000
MEDIA_DAYS = 7
LOG_DAYS = 7
COPIES = 3
STAMP = re.compile(r"\d{8}-\d{6}")
EXPORTS = {
    "checks": "SELECT id AS check_id, facility_id, capture_ms, finished_ms, status, reason, method "
    "FROM batch ORDER BY id",
    "results": "SELECT batch_id AS check_id, bay_id, state, score FROM observation "
    "ORDER BY batch_id, bay_id",
    "stays": "SELECT facility_id, bay_id, status, stay_min, held_ms, checked_in_ms, departure_ms, "
    "ended_ms FROM allocation ORDER BY held_ms, bay_id",
}


class KeepError(Exception):
    """A backup, restore or export could not be made. Nothing was half done."""


def backups(config: Config) -> list[Path]:
    folder = config.mode_dir / "backups"
    found = folder.iterdir() if folder.is_dir() else ()
    return sorted(p for p in found if p.is_dir() and STAMP.fullmatch(p.name))


def forget_file(config: Config, name: str) -> None:
    """Remove one stored picture or clip, also from backups."""
    for folder in (config.mode_dir, *backups(config)):
        (folder / "media" / name).unlink(missing_ok=True)


def clean(config: Config, con: sqlite3.Connection, wall: int) -> dict[str, int]:
    """Remove what is past its time. Bookings and results stay, without a visitor."""
    done = {}
    try:
        now = clock_for(config.mode).now(con) if config.mode != "live" else wall
    except ClockError:
        now = None  # no replay loaded, so there are no bookings
    con.execute("PRAGMA secure_delete = ON")
    with write_tx(con):
        if now is not None:
            old = now - DAY_MS
            for name, sql in (
                (
                    "bookings_unlinked",
                    "UPDATE allocation SET visitor_id = NULL WHERE visitor_id IS NOT NULL "
                    "AND status NOT IN ('held', 'active') "
                    "AND COALESCE(ended_ms, hold_expires_ms) <= ?",
                ),
                (
                    "requests_unlinked",
                    "UPDATE advance_request SET visitor_id = NULL, code_hash = NULL "
                    "WHERE (visitor_id IS NOT NULL OR code_hash IS NOT NULL) "
                    "AND status <> 'pending' AND window_end_ms <= ?",
                ),
                ("replies_deleted", "DELETE FROM idempotency WHERE created_ms <= ?"),
                (
                    "visitors_deleted",
                    "DELETE FROM visitor WHERE created_ms <= ? "
                    "AND id NOT IN "
                    "(SELECT visitor_id FROM allocation WHERE visitor_id IS NOT NULL) "
                    "AND id NOT IN "
                    "(SELECT visitor_id FROM advance_request WHERE visitor_id IS NOT NULL)",
                ),
            ):
                done[name] = con.execute(sql, (old,)).rowcount
        con.execute(
            "DELETE FROM operator_session WHERE last_used_ms <= ?", (wall - OPERATOR_IDLE_MS,)
        )
        done["pictures_deleted"] = 0
        if config.mode == "live":  # replay photos are the public PKLot set
            done["pictures_deleted"] = con.execute(
                "UPDATE media SET deleted_ms = ? "
                "WHERE deleted_ms IS NULL AND session_label IS NULL "
                "AND received_ms <= ? AND id NOT IN "
                "(SELECT media_id FROM batch WHERE status = 'running' AND media_id IS NOT NULL)",
                (wall, wall - MEDIA_DAYS * DAY_MS),
            ).rowcount
    # Also finishes a deletion that was interrupted between the record and the file.
    for row in con.execute("SELECT stored_name FROM media WHERE deleted_ms IS NOT NULL"):
        forget_file(config, row["stored_name"])
    for file in (config.mode_dir / "logs").glob("*.log.*"):
        if file.stat().st_mtime * 1000 <= wall - LOG_DAYS * DAY_MS:
            file.unlink(missing_ok=True)
    return done


def _digest(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _check(con: sqlite3.Connection) -> None:
    if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise KeepError("The database copy is damaged.")
    if con.execute("PRAGMA foreign_key_check").fetchone():
        raise KeepError("The database copy has broken links.")


def make_backup(config: Config) -> Path:
    """A complete copy while the service runs. Keeps the last three."""
    folder = config.mode_dir / "backups"
    name = datetime.now().strftime("%Y%m%d-%H%M%S")
    final, draft = folder / name, folder / f"{name}.part"
    if final.exists() or draft.exists():
        raise KeepError("A backup was made this second. Try again.")
    (draft / "media").mkdir(parents=True)
    try:
        with (
            closing(connect(config.db_path, config.mode)) as con,
            closing(sqlite3.connect(draft / "parking.db")) as copy,
        ):
            con.backup(copy)
            copy.execute("PRAGMA journal_mode = DELETE")
            _check(copy)
            names = copy.execute("SELECT stored_name FROM media WHERE deleted_ms IS NULL")
            for (stored,) in names.fetchall():
                source = config.mode_dir / "media" / stored
                if source.is_file():
                    shutil.copy2(source, draft / "media" / stored)
        if (config.mode_dir / "layouts").is_dir():
            shutil.copytree(config.mode_dir / "layouts", draft / "layouts")
        files = {p.relative_to(draft).as_posix(): _digest(p) for p in _files(draft)}
        (draft / "files.json").write_text(json.dumps(files, indent=1), encoding="utf-8")
        draft.rename(final)
    except BaseException:
        shutil.rmtree(draft, ignore_errors=True)
        raise
    for old in backups(config)[:-COPIES]:
        shutil.rmtree(old)
    return final


def _files(folder: Path) -> list[Path]:
    return sorted(p for p in folder.rglob("*") if p.is_file())


def restore(config: Config, source: Path) -> dict[str, int]:
    """Copy a backup into the empty data folder named in the settings. Never overwrites."""
    if config.db_path.exists():
        raise KeepError("There is already a database here. Set a new 'data_dir' in config.toml.")
    try:
        listed = json.loads((source / "files.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise KeepError("This is not a complete backup folder.") from None
    # A picture may be missing because it was deleted on purpose after the backup.
    for name, digest in listed.items():
        path = source / name
        if not path.resolve().is_relative_to(source.resolve()):
            raise KeepError("This backup lists a file outside its folder.")
        if path.is_file() and _digest(path) == digest:
            continue
        if path.is_file() or not name.startswith("media/"):
            raise KeepError(f"{name} is damaged or missing.")
    config.mode_dir.mkdir(parents=True, exist_ok=True)
    draft = config.mode_dir / "restore.part"
    try:
        for name in listed:
            if (source / name).is_file() and not name.endswith("parking.db"):
                (config.mode_dir / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source / name, config.mode_dir / name)
        shutil.copy2(source / "parking.db", draft)
        migrate(draft, config.mode)  # the backup may come from an older version
        with closing(connect(draft, config.mode)) as con:
            _check(con)
            con.execute("DELETE FROM lease")
            con.execute("DELETE FROM operator_session")
            clean(config, con, wall_ms())
            con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            con.execute("PRAGMA journal_mode = DELETE")
            counts = {
                table: con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608
                for table in ("facility", "bay", "batch", "observation", "media", "allocation")
            }
        draft.rename(config.db_path)  # last, so a stopped restore is never used
    except DatabaseError as error:
        raise KeepError(str(error)) from error
    finally:
        for left in (draft, *config.mode_dir.glob("before-*.db")):
            left.unlink(missing_ok=True)  # the backup itself is the older copy
    return counts


def export(config: Config, folder: Path) -> list[Path]:
    """Results for the report. No visitor, code, file name, camera or operator note."""
    folder.mkdir(parents=True, exist_ok=True)
    made = []
    with closing(connect(config.db_path, config.mode)) as con:
        for name, sql in EXPORTS.items():
            found = con.execute(sql)
            heads = [c[0] for c in found.description]
            path = folder / f"{name}.csv"
            with path.open("x", encoding="utf-8", newline="") as file:
                writer = csv.writer(file, lineterminator="\n")
                writer.writerow([h.replace("_ms", "_at") for h in heads])
                for row in found:
                    writer.writerow(
                        [
                            to_iso(v) if h.endswith("_ms") and v is not None else v
                            for h, v in zip(heads, row, strict=True)
                        ]
                    )
            made.append(path)
    return made


def run(command: str, config: Config, folder: Path | None) -> int:
    start = time.perf_counter()
    if command == "clean":
        with closing(connect(config.db_path, config.mode)) as con:
            for name, count in clean(config, con, wall_ms()).items():
                print(f"{name.replace('_', ' ')}: {count}")
    elif command == "backup":
        print(f"Backup saved: {make_backup(config)}")
    elif command == "restore":
        print("Restored: " + ", ".join(f"{n} {t}" for t, n in restore(config, folder).items()))
    else:
        print("Saved " + ", ".join(p.name for p in export(config, folder)))
    print(f"Done in {time.perf_counter() - start:.1f} s.")
    return 0
