import pytest

from parking.clock import (
    ClockError,
    LiveClock,
    ReplayClock,
    from_iso,
    in_period,
    to_iso,
    to_ist,
)
from parking.db import connect, migrate

from .conftest import START


def test_period_includes_start_and_excludes_end():
    end = START + 420_000
    assert in_period(START, START, end)
    assert in_period(end - 1, START, end)
    assert not in_period(end, START, end)
    assert not in_period(end + 1000, START, end)
    assert not in_period(START - 1, START, end)


def test_utc_storage_and_indian_display():
    assert to_iso(START) == "2026-12-26T04:30:00Z"
    assert to_ist(START) == "26 Dec 2026, 10:00:00 IST"
    assert from_iso("2026-12-26T10:00:00+05:30") == START
    assert from_iso(to_iso(START + 7)) == START + 7
    with pytest.raises(ValueError):
        from_iso("2026-12-26T10:00:00")


def test_replay_moves_only_forwards_and_resets(con, config):
    clock = ReplayClock()
    assert clock.now(con) == START
    assert clock.advance(con, 300_000) == START + 300_000
    for bad in (0, -1):
        with pytest.raises(ClockError):
            clock.advance(con, bad)
    other = connect(config.db_path, "test")  # same as a restart
    assert clock.now(other) == START + 300_000
    assert clock.reset(other) == START == clock.now(con)
    other.close()


@pytest.fixture
def live(tmp_path):
    path = tmp_path / "live.db"
    migrate(path, "live")
    db = connect(path, "live")
    yield db, path
    db.close()


def test_simulated_time_cannot_touch_live_data(live, con):
    db, _ = live
    clock = ReplayClock()
    for action in (
        lambda: clock.start(db, START),
        lambda: clock.now(db),
        lambda: clock.advance(db, 1000),
        lambda: clock.reset(db),
    ):
        with pytest.raises(ClockError, match="live"):
            action()
    real = LiveClock(lambda: START)
    before = real.now(db)
    clock.advance(con, 9_000_000)
    assert real.now(db) == before


def test_live_clock_moving_backwards_is_noticed_after_restart(live):
    db, path = live
    LiveClock(lambda: START).now(db)
    again = connect(path, "live")
    assert LiveClock(lambda: START - 5_000).now(again) == START - 5_000
    with pytest.raises(ClockError, match="backwards"):
        LiveClock(lambda: START - 5_001).now(again)
    assert LiveClock(lambda: START + 1).now(again) == START + 1
    again.close()
