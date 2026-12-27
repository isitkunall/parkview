import shutil
import sqlite3
import threading

import pytest

from parking.db import MIGRATIONS, DatabaseError, connect, get_meta, migrate, write_tx

from .conftest import START, add_hold


def tables(path):
    with sqlite3.connect(path) as db:
        return {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def test_apply_twice(tmp_path):
    path = tmp_path / "a.db"
    assert migrate(path, "test") == 2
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
    (steps / "003_note.sql").write_text("ALTER TABLE facility ADD COLUMN note TEXT;")
    assert migrate(path, "test", steps) == 1
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT id, note FROM facility").fetchall() == [("old", None)]
    assert "facility" in tables(tmp_path / "before-003.db")


def test_failed_step_is_undone_completely(tmp_path):
    steps, path = tmp_path / "steps", tmp_path / "a.db"
    shutil.copytree(MIGRATIONS, steps)
    migrate(path, "test", steps)
    before = tables(path)
    (steps / "003_bad.sql").write_text("CREATE TABLE extra (id INTEGER); SELECT * FROM nowhere;")
    with pytest.raises(sqlite3.OperationalError):
        migrate(path, "test", steps)
    assert tables(path) == before
    (steps / "003_bad.sql").write_text("CREATE TABLE extra (id INTEGER);")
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
        con.execute("INSERT INTO facility (id, name) VALUES ('demo-lot', 'Again')")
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
