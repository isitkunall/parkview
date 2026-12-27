import shutil
import sqlite3
import threading

import pytest

from parking.db import MIGRATIONS, DatabaseError, connect, get_meta, migrate, write_tx
from parking.replay import next_step

from .conftest import PHRASE_HASH, START, add_hold


def tables(path):
    with sqlite3.connect(path) as db:
        return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_apply_twice(tmp_path):
    path = tmp_path / "a.db"
    assert migrate(path, "test") == 3
    before = tables(path)
    assert migrate(path, "test") == 0
    assert tables(path) == before
    assert len(before) == 20


def test_schema_matches_the_approved_design():
    import re

    design = (MIGRATIONS.parents[1] / "docs" / "schema.md").read_text(encoding="utf-8")
    sql = "\n".join(re.findall(r"```sql\n(.*?)```", design, re.S))
    built = (MIGRATIONS / "001_initial.sql").read_text(encoding="utf-8")
    squash = lambda s: re.sub(r"\s+", " ", re.sub(r"--.*", "", s)).strip()  # noqa: E731
    assert squash(sql) == squash(built)


def test_upgrade_keeps_data_and_makes_backup(tmp_path):
    steps, path = tmp_path / "steps", tmp_path / "a.db"
    shutil.copytree(MIGRATIONS, steps)
    migrate(path, "test", steps)
    with sqlite3.connect(path) as db:
        db.execute("INSERT INTO facility (id, name) VALUES ('old', 'Old site')")
    (steps / "004_note.sql").write_text("ALTER TABLE facility ADD COLUMN note TEXT;")
    assert migrate(path, "test", steps) == 1
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT id, note FROM facility").fetchall() == [("old", None)]
    assert "facility" in tables(tmp_path / "before-004.db")


def test_car_park_gets_its_new_code_with_all_its_rows(tmp_path):
    """D-020: an installed version has rows under the old code in many tables."""
    old, path = tmp_path / "old", tmp_path / "a.db"
    old.mkdir()
    for number in ("001_initial.sql", "002_pass_check.sql"):
        shutil.copy(MIGRATIONS / number, old)
    migrate(path, "test", old)
    with sqlite3.connect(path) as db:
        db.executescript("""
        INSERT INTO facility (id, name) VALUES ('demo-lot', 'B7 Demo Car Park (schematic)');
        INSERT INTO facility (id, name) VALUES ('other', 'Other');
        INSERT INTO layout VALUES (1, 'demo-lot', 1, 9, 9, 'x');
        INSERT INTO node VALUES (1, 'E', 0, 0);
        INSERT INTO bay (facility_id, id, zone) VALUES ('demo-lot', 'A01', 'A');
        INSERT INTO bay (facility_id, id, zone) VALUES ('other', 'A01', 'A');
        INSERT INTO bay_shape VALUES ('demo-lot', 1, 'A01', 'E', '[]', '[]');
        INSERT INTO bay_state VALUES ('demo-lot', 'A01', 1, NULL);
        INSERT INTO device (id, facility_id) VALUES ('cam', 'demo-lot');
        INSERT INTO media VALUES
          (1, 'demo-lot', 'still', 'replay', NULL, 'h', 'n', 1, 1, NULL, NULL);
        INSERT INTO batch VALUES (1, 'demo-lot', 1, 1, 1, 1, 1, 1, 1, 'published', NULL, 'm');
        INSERT INTO observation VALUES ('demo-lot', 1, 'A01', 'vacant', 0.1, NULL);
        INSERT INTO visitor VALUES (1, 'h', 1);
        INSERT INTO allocation (id, facility_id, bay_id, visitor_id, status, stay_min, held_ms,
          hold_expires_ms) VALUES ('a', 'demo-lot', 'A01', 1, 'held', 60, 1, 2);
        INSERT INTO advance_request VALUES
          ('r', 'demo-lot', 1, 'c', 0, 1800000, 60, 'pending', NULL, 1);
        INSERT INTO audit VALUES (1, 1, 'operator', 'block', 'demo-lot', 'A01');
        INSERT INTO meta VALUES ('scenario', '{"facility": "demo-lot", "steps": [1]}');
        """)
        names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")]
        count = {n: db.execute(f"SELECT count(*) FROM {n}").fetchone()[0] for n in names}  # noqa: S608
    assert migrate(path, "test") == 1
    with sqlite3.connect(path) as db:
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        for name in names:
            found = db.execute(f"SELECT * FROM {name}").fetchall()  # noqa: S608
            assert len(found) == count[name] or name == "meta"
            assert "demo-lot" not in str(found), name
        assert db.execute("SELECT name FROM facility WHERE id = 'b7-lot'").fetchone() == (
            "B7 Car Park (schematic)",
        )
        assert get_meta_text(db) == '{"facility":"b7-lot","steps":[1]}'


def test_photos_are_still_checked_after_the_new_code(tmp_path):
    """The camera settings are files. Without them every photo check would fail."""
    from parking.__main__ import main
    from parking.config import load_config
    from parking.worker import Worker

    toml = tmp_path / "config.toml"
    toml.write_text(
        f'mode = "replay"\ndata_dir = "data"\n[security]\nsecret_key = "{"k" * 40}"\n'
        f'operator_passphrase_hash = "{PHRASE_HASH}"\n[server]\nallowed_hosts = ["localhost"]\n',
        encoding="utf-8",
    )
    root, end = MIGRATIONS.parents[1], ["--config", str(toml)]
    photo = str(root / "media/calibration/2013-03-09_07_30_01.jpg")
    vision = ["--vision", str(root / "layouts/b7-lot.vision.json")]
    assert main(["migrate", *end]) == 0
    layout = [str(root / "layouts/b7-lot.json"), "b7-lot", photo]
    assert main(["import-layout", *layout, *vision, *end]) == 0
    replay = [str(root / "media"), str(root / "layouts/b7-lot.replay.json")]
    assert main(["load-replay", *replay, *end]) == 0

    config = load_config(toml)
    back = (MIGRATIONS / "003_car_park_name.sql").read_text(encoding="utf-8")
    back = back.replace("demo-lot", "?").replace("b7-lot", "demo-lot").replace("?", "b7-lot")
    with sqlite3.connect(config.db_path) as db:  # as version 3.0 left it
        db.executescript(
            f"BEGIN; {back}; DELETE FROM meta WHERE key = 'migration_003';"
            "UPDATE meta SET value = '2' WHERE key = 'schema_version'; COMMIT;"
        )
    db.close()
    for path in (config.mode_dir / "layouts").iterdir():
        path.rename(path.with_name(path.name.replace("b7-lot", "demo-lot")))

    assert main(["migrate", *end]) == 0
    names = sorted(p.name for p in (config.mode_dir / "layouts").iterdir())
    assert names == ["b7-lot-1.json", "b7-lot-1.photo"]
    con = connect(config.db_path, config.mode)
    next_step(con)
    worker = Worker(config)
    worker.start()
    worker.tick()
    worker.stop()
    found = con.execute("SELECT facility_id, status, reason FROM batch").fetchall()
    con.close()
    assert [tuple(r) for r in found] == [("b7-lot", "published", None)]


def get_meta_text(db):
    return db.execute("SELECT value FROM meta WHERE key = 'scenario'").fetchone()[0]


def test_failed_step_is_undone_completely(tmp_path):
    steps, path = tmp_path / "steps", tmp_path / "a.db"
    shutil.copytree(MIGRATIONS, steps)
    migrate(path, "test", steps)
    before = tables(path)
    (steps / "004_bad.sql").write_text("CREATE TABLE extra (id INTEGER); SELECT * FROM nowhere;")
    with pytest.raises(sqlite3.OperationalError):
        migrate(path, "test", steps)
    assert tables(path) == before
    (steps / "004_bad.sql").write_text("CREATE TABLE extra (id INTEGER);")
    assert migrate(path, "test", steps) == 1


def test_edited_old_step_is_refused(tmp_path):
    steps, path = tmp_path / "steps", tmp_path / "a.db"
    shutil.copytree(MIGRATIONS, steps)
    migrate(path, "test", steps)
    first = steps / "001_initial.sql"
    first.write_text(first.read_text(encoding="utf-8") + "\n-- edited", encoding="utf-8")
    with pytest.raises(DatabaseError, match="changed after"):
        migrate(path, "test", steps)


def test_modes_cannot_share_a_database(tmp_path):
    path = tmp_path / "a.db"
    migrate(path, "test")
    for action in (migrate, connect):
        with pytest.raises(DatabaseError, match="belongs to 'test'"):
            action(path, "live")


def test_missing_database_is_not_created_silently(tmp_path):
    with pytest.raises(DatabaseError, match="migrate"):
        connect(tmp_path / "none.db", "test")
    assert not (tmp_path / "none.db").exists()


def visitors(con, count):
    for number in range(1, count + 1):
        con.execute("INSERT INTO visitor VALUES (?, ?, ?)", (number, f"h{number}", START))


def test_bad_and_duplicate_rows_are_refused(con):
    visitors(con, 2)
    add_hold(con, "one", "A03", 1)
    for args in (("two", "A03", 2), ("three", "B02", 1), ("four", "C01", 2)):
        with pytest.raises(sqlite3.IntegrityError):
            add_hold(con, *args)
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("INSERT INTO facility (id, name) VALUES ('b7-lot', 'Again')")
    with pytest.raises(sqlite3.IntegrityError):
        con.execute("UPDATE allocation SET status = 'active'")


def test_write_tx_undoes_everything(con):
    with pytest.raises(RuntimeError):
        with write_tx(con):
            con.execute("UPDATE facility SET is_open = 0")
            raise RuntimeError("stop")
    assert con.execute("SELECT sum(is_open) FROM facility").fetchone()[0] == 2


def test_only_one_of_eight_gets_the_last_bay(con, config):
    visitors(con, 8)
    gate, won = threading.Barrier(8), []

    def attempt(number):
        db = connect(config.db_path, "test")
        gate.wait()
        try:
            with write_tx(db):
                add_hold(db, f"h{number}", "B02", number)
            won.append(number)
        except sqlite3.IntegrityError:
            pass
        finally:
            db.close()

    threads = [threading.Thread(target=attempt, args=(n,)) for n in range(1, 9)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(won) == 1
    assert con.execute("SELECT count(*) FROM allocation").fetchone()[0] == 1


def test_data_survives_reopening(con, config):
    visitors(con, 1)
    add_hold(con, "one", "A03", 1)
    con.close()
    again = connect(config.db_path, "test")
    assert again.execute("SELECT id FROM allocation").fetchone()["id"] == "one"
    assert get_meta(again, "mode") == "test"
    again.close()
