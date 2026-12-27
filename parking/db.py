"""SQLite connections, migrations and transactions."""

from __future__ import annotations

import hashlib
import re
import shutil
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path

MIGRATIONS = Path(__file__).parent / "migrations"
BUSY_MS = 2000


class DatabaseError(Exception):
    """The database cannot be used as it is."""


def _open(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(path, isolation_level=None, timeout=BUSY_MS / 1000)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con


def get_meta(con: sqlite3.Connection, key: str) -> str | None:
    row = con.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(con: sqlite3.Connection, key: str, value: str) -> None:
    con.execute(
        "INSERT INTO meta (key, value) VALUES (?, ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value",
        (key, value),
    )


def _applied(con: sqlite3.Connection) -> int:
    found = con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='meta'").fetchone()
    return int(get_meta(con, "schema_version") or 0) if found else 0


def _files(folder: Path) -> list[tuple[int, Path]]:
    files = []
    for path in sorted(folder.glob("*.sql")):
        match = re.match(r"(\d{3})_", path.name)
        if not match:
            raise DatabaseError(f"Migration name must start with three digits: {path.name}")
        files.append((int(match.group(1)), path))
    if [n for n, _ in files] != list(range(1, len(files) + 1)):
        raise DatabaseError("Migrations must be numbered 001, 002, ... without gaps.")
    return files


def latest_version(folder: Path = MIGRATIONS) -> int:
    return len(_files(folder))


def migrate(path: Path, mode: str, folder: Path = MIGRATIONS) -> int:
    """Bring the database up to date. Returns how many steps ran.

    Each step is one transaction. Existing data is backed up before the first step.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    files = _files(folder)
    with closing(_open(path)) as con:
        done = _applied(con)
        if done:
            _check_mode(con, mode)
        if done > len(files):
            raise DatabaseError("This database was made by a newer version of the program.")
        for number, file in files[:done]:
            if get_meta(con, f"migration_{number:03d}") != _digest(file):
                raise DatabaseError(f"{file.name} changed after it was applied. Add a new step.")
        if done and done < len(files):
            with closing(sqlite3.connect(path.with_name(f"before-{done + 1:03d}.db"))) as copy:
                con.backup(copy)
        for number, file in files[done:]:
            old = _copy_settings(path.parent / "layouts") if number == 3 else []
            try:
                con.executescript("BEGIN IMMEDIATE;\n" + file.read_text(encoding="utf-8"))
                if not con.in_transaction:
                    raise DatabaseError(f"{file.name} must not end the transaction itself.")
                set_meta(con, "schema_version", str(number))
                set_meta(con, f"migration_{number:03d}", _digest(file))
                if number == 1:
                    set_meta(con, "mode", mode)
                con.execute("COMMIT")
            except BaseException:
                if con.in_transaction:
                    con.execute("ROLLBACK")
                raise
            for left in old:  # only after the database uses the new names
                left.unlink()
        return len(files) - done


def _copy_settings(folder: Path) -> list[Path]:
    """D-020: camera settings are kept in files named after the car park. Returns the old ones."""
    old = sorted(folder.glob("demo-lot-*"))
    for path in old:
        shutil.copy2(path, path.with_name(path.name.replace("demo-lot", "b7-lot", 1)))
    return old


def _digest(file: Path) -> str:
    text = file.read_text(encoding="utf-8")  # newline style does not matter
    return hashlib.sha256(text.encode()).hexdigest()


def _check_mode(con: sqlite3.Connection, mode: str) -> None:
    stored = get_meta(con, "mode")
    if stored != mode:
        raise DatabaseError(f"This database belongs to '{stored}' mode, not '{mode}'.")


def connect(path: Path, mode: str) -> sqlite3.Connection:
    """Open an existing, up-to-date database of the right mode."""
    path = Path(path)
    if not path.is_file():
        raise DatabaseError("The database does not exist. Run: python -m parking migrate")
    con = _open(path)
    try:
        if _applied(con) != latest_version():
            raise DatabaseError("The database needs an update. Run: python -m parking migrate")
        _check_mode(con, mode)
    except BaseException:
        con.close()
        raise
    return con


@contextmanager
def write_tx(con: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Check and write together. Any error undoes everything."""
    con.execute("BEGIN IMMEDIATE")
    try:
        yield con
    except BaseException:
        con.execute("ROLLBACK")
        raise
    con.execute("COMMIT")
