"""Old data is deleted on time, and a backup can be used in a new folder."""

import hashlib
import json
import os
import sqlite3
from contextlib import closing
from dataclasses import replace

import pytest

from parking.availability import snapshot
from parking.clock import LiveClock, ReplayClock
from parking.db import connect, migrate
from parking.keep import (
    DAY_MS,
    KeepError,
    backups,
    clean,
    export,
    forget_file,
    make_backup,
    restore,
)
from parking.web import create_app
from parking.worker import Worker

from .conftest import START, add_sites
from .helpers import MIN, add_layouts, rows, show
from .test_access import LOCAL
from .test_bookings import Phone


@pytest.fixture
def site(con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    return con


@pytest.fixture
def app(config, site):
    return create_app(config, lambda: START)


def test_visitor_link_is_removed_after_a_day(site, config, app):
    done, staying = Phone(app), Phone(app)
    done.do(done.hold(), "cancel")
    staying.arrive(staying.hold())
    done.ask()
    ReplayClock().advance(site, DAY_MS - MIN)
    clean(config, site, START)
    assert rows(site, "SELECT count(*) FROM allocation WHERE visitor_id IS NOT NULL") == [(2,)]
    ReplayClock().advance(site, MIN)
    clean(config, site, START)
    # The ended booking stays for the results. The running one keeps its owner.
    assert rows(
        site, "SELECT status, visitor_id IS NULL FROM allocation ORDER BY held_ms, status DESC"
    ) == [("cancelled", 1), ("active", 0)]
    assert rows(site, "SELECT count(*) FROM idempotency") == [(0,)]
    assert staying.client.get("/api/me", **LOCAL).json["allocations"][0]["status"] == "active"
    ReplayClock().advance(site, 60 * MIN)
    Worker(config).tick()  # records that the plan lapsed
    clean(config, site, START)
    assert rows(site, "SELECT status, visitor_id, code_hash FROM advance_request") == [
        ("lapsed", None, None)
    ]
    assert rows(site, "SELECT count(*) FROM visitor") == [(1,)]
    assert rows(site, "PRAGMA foreign_key_check") == []


@pytest.fixture
def live(config):
    live = replace(config, mode="live")
    migrate(live.db_path, "live")
    db = connect(live.db_path, "live")
    add_sites(db)
    (live.mode_dir / "media").mkdir()
    yield live, db
    db.close()


def picture(live, db, name, received, label=None):
    (live.mode_dir / "media" / name).write_bytes(name.encode())
    db.execute(
        "INSERT INTO media (facility_id, kind, source, sha256, stored_name, original_capture_ms, "
        "received_ms, session_label) VALUES ('demo-lot', 'still', 'operator', ?, ?, ?, ?, ?)",
        (name, name, received, received, label),
    )


def test_live_pictures_are_deleted_after_seven_days(live):
    live, db = live
    picture(live, db, "old", START - 7 * DAY_MS)
    picture(live, db, "new", START - 7 * DAY_MS + 1)
    picture(live, db, "chosen", START - 30 * DAY_MS, label="evaluation")
    logs = live.mode_dir / "logs"
    logs.mkdir()
    for name, age in (("web.log.2026-12-01", 8), ("web.log.2026-12-25", 1), ("web.log", 9)):
        (logs / name).write_text("x")
        os.utime(logs / name, (START / 1000 - age * 86_400,) * 2)
    copy = make_backup(live)
    assert (copy / "media" / "old").is_file()
    assert clean(live, db, START)["pictures_deleted"] == 1
    left = {p.name for p in (live.mode_dir / "media").iterdir()}
    assert left == {"new", "chosen"} == {p.name for p in (copy / "media").iterdir()}
    assert {p.name for p in logs.iterdir()} == {"web.log.2026-12-25", "web.log"}
    assert rows(db, "SELECT count(*) FROM media") == [(3,)]  # the record stays


def test_interrupted_deletion_is_finished(live):
    live, db = live
    picture(live, db, "half", START)
    db.execute("UPDATE media SET deleted_ms = ?", (START,))  # stopped before the file went
    clean(live, db, START)
    assert not (live.mode_dir / "media" / "half").exists()


def test_worker_cleans_every_hour(live):
    live, db = live
    moment = [START]
    worker = Worker(live, clock=LiveClock(lambda: moment[0]), wall=lambda: moment[0])
    picture(live, db, "old", START - 7 * DAY_MS + 30 * MIN)
    worker.tick()
    assert (live.mode_dir / "media" / "old").exists()
    moment[0] += 60 * MIN
    worker.tick()
    assert not (live.mode_dir / "media" / "old").exists()
    worker.stop()


def test_backup_of_an_older_version_is_brought_up_to_date(site, config, app, tmp_path):
    Phone(app).hold()
    copy = make_backup(config)
    with closing(sqlite3.connect(copy / "parking.db")) as old:  # as version 1 left it
        old.executescript(
            "DROP TABLE pass_check; DELETE FROM meta WHERE key = 'migration_002';"
            "UPDATE meta SET value = '1' WHERE key = 'schema_version';"
        )
    listed = json.loads((copy / "files.json").read_text(encoding="utf-8"))
    listed["parking.db"] = hashlib.sha256((copy / "parking.db").read_bytes()).hexdigest()
    (copy / "files.json").write_text(json.dumps(listed), encoding="utf-8")
    new = replace(config, data_dir=tmp_path / "new")
    assert restore(new, copy)["allocation"] == 1
    with closing(connect(new.db_path, new.mode)) as db:
        assert rows(db, "SELECT count(*) FROM pass_check") == [(0,)]
        assert rows(db, "SELECT status FROM allocation") == [("held",)]
    assert not list(new.mode_dir.glob("before-*")) and not list(new.mode_dir.glob("restore*"))


def test_restore_into_a_new_folder(site, config, app, tmp_path):
    holder = Phone(app)
    booking = holder.hold()
    before = rows(site, "SELECT id, bay_id, status, hold_expires_ms FROM allocation")
    (config.mode_dir / "media").mkdir()
    (config.mode_dir / "layouts").mkdir()
    (config.mode_dir / "media" / "n").write_bytes(b"picture")
    copy = make_backup(config)
    holder.do(booking, "cancel")  # after the backup, so this change is lost

    new = replace(config, data_dir=tmp_path / "second")
    counts = restore(new, copy)
    assert counts["allocation"] == 1 and counts["observation"] == 10
    with closing(connect(new.db_path, "test")) as con:
        assert rows(con, "SELECT id, bay_id, status, hold_expires_ms FROM allocation") == before
        assert rows(con, "PRAGMA integrity_check") == [("ok",)]
        now = ReplayClock().now(con)
        assert snapshot(con, "demo-lot", now).bays[booking["bay"]][0] == "held"
        ReplayClock().advance(con, 8 * MIN)  # the old image must not be used again
        assert snapshot(con, "demo-lot", now + 8 * MIN).site_status == "unknown"
    # The visitor's own browser still works with the restored data.
    same = create_app(new, lambda: START).test_client()
    same.set_cookie("pv", holder.client.get_cookie("pv").value)
    assert same.get("/readyz", **LOCAL).status_code == 200
    with pytest.raises(KeepError, match="already a database"):
        restore(new, copy)


@pytest.mark.parametrize("harm", ["change", "remove", "list"])
def test_damaged_backup_is_refused(site, config, tmp_path, harm):
    copy = make_backup(config)
    if harm == "change":
        with (copy / "parking.db").open("ab") as file:
            file.write(b"x")
    elif harm == "remove":
        (copy / "parking.db").unlink()
    else:
        (copy / "files.json").unlink()
    new = replace(config, data_dir=tmp_path / "second")
    with pytest.raises(KeepError):
        restore(new, copy)
    assert not new.db_path.exists()


def test_backup_of_another_mode_is_refused(site, config, tmp_path):
    copy = make_backup(config)
    with pytest.raises(KeepError, match="mode"):
        restore(replace(config, mode="live", data_dir=tmp_path / "second"), copy)


def test_three_copies_are_kept(site, config, monkeypatch):
    import parking.keep as keep

    class Time:
        second = 0

        @classmethod
        def now(cls):
            from datetime import datetime

            cls.second += 1
            return datetime(2026, 12, 26, 10, 0, cls.second)

    monkeypatch.setattr(keep, "datetime", Time)
    (config.mode_dir / "backups" / "notes").mkdir(parents=True)
    for _ in range(5):
        make_backup(config)
    assert [p.name[-1] for p in backups(config)] == ["3", "4", "5"]
    assert (config.mode_dir / "backups" / "notes").is_dir()  # other folders are left alone


def test_failed_backup_leaves_nothing(site, config, monkeypatch):
    monkeypatch.setattr("parking.keep._digest", lambda _: (_ for _ in ()).throw(OSError("full")))
    with pytest.raises(OSError):
        make_backup(config)
    assert list((config.mode_dir / "backups").iterdir()) == []


def test_export_has_no_private_fields(site, config, app, tmp_path):
    phone = Phone(app)
    booking = phone.hold()
    site.execute(
        "INSERT INTO audit (at_ms, actor, action, detail) VALUES (1, 'operator', 'x', 'n')"
    )
    files = export(config, tmp_path / "out")
    everything = "".join(p.read_text(encoding="utf-8") for p in files)
    assert "B02" in everything and "2026-12-26T04:30:00Z" in everything
    private = [booking["allocation"], phone.token, phone.client.get_cookie("pv").value]
    private += [r[0] for r in rows(site, "SELECT cookie_hash FROM visitor")]
    private += [r[0] for r in rows(site, "SELECT stored_name FROM media")]
    for value in [*private, "visitor", "sha256", "stored_name"]:
        assert value not in everything


def test_locked_database_answers_quickly_and_recovers(site, config, app):
    phone = Phone(app)
    with closing(sqlite3.connect(config.db_path, isolation_level=None)) as other:
        other.execute("BEGIN IMMEDIATE")
        phone.hold(key="locked-key-00000001")
        assert (phone.status, phone.error) == (503, "unavailable")
        other.execute("ROLLBACK")
    first = phone.hold(key="locked-key-00000001")
    assert phone.status == 201 and first["bay"] == "B02"
    assert rows(site, "SELECT count(*) FROM allocation") == [(1,)]


def test_forget_file_ignores_what_is_gone(config):
    forget_file(config, "never-there")
