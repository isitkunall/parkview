import threading

import pytest

from parking import batch as module
from parking.availability import snapshot
from parking.batch import BatchBusy, Job, JobFailed, claim, fail, publish
from parking.clock import ClockError, LiveClock
from parking.db import connect, migrate, write_tx
from parking.vision import Result
from parking.worker import LeaseHeld, Worker, busy, request_job, worker_alive

from .conftest import START
from .helpers import BAYS, MIN, add_layouts, add_media, result, rows, show


@pytest.fixture
def site(con):
    add_layouts(con)
    return con


def begin(con, at, media=None):
    with write_tx(con):
        return claim(con, Job("demo-lot", media or add_media(con, at), at, at))


def test_result_appears_only_when_complete(site, config):
    show(site, START, vacant=["A03"])
    batch, _ = begin(site, START + 5 * MIN)
    reader = connect(config.db_path, "test")
    assert snapshot(reader, "demo-lot", START + 5 * MIN).offerable == ["A03"]
    publish(site, batch, result(vacant=["B02"]), START + 5 * MIN, lambda: START + 5 * MIN)
    assert snapshot(reader, "demo-lot", START + 5 * MIN).offerable == ["B02"]
    reader.close()


def test_interrupted_save_changes_nothing(site, monkeypatch):
    show(site, START, vacant=["A03"])
    batch, _ = begin(site, START + 5 * MIN)
    monkeypatch.setattr(module, "_close_forgotten", lambda *_: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        publish(site, batch, result(), START + 5 * MIN, lambda: START + 5 * MIN)
    assert rows(site, "SELECT count(*) FROM observation") == [(10,)]
    s = snapshot(site, "demo-lot", START + 5 * MIN)
    assert (s.offerable, s.last_attempt) == (["A03"], "ok")
    fail(site, batch, "analysis_error")
    s = snapshot(site, "demo-lot", START + 5 * MIN)
    assert (s.offerable, s.last_attempt) == (["A03"], "failed")  # visible, old result still runs


def test_missing_bay_is_refused(site):
    batch, _ = begin(site, START)
    part = Result("", {b: r for b, r in result().bays.items() if b != "A01"})
    with pytest.raises(JobFailed, match="incomplete"):
        publish(site, batch, part, START, lambda: START)
    assert rows(site, "SELECT count(*) FROM observation") == [(0,)]


def test_older_image_becomes_history_only(site):
    show(site, START + 5 * MIN)
    for late in (START, START + 5 * MIN):
        assert show(site, late, vacant=BAYS) == "superseded"
    assert snapshot(site, "demo-lot", START + 6 * MIN).site_status == "full"


def test_same_image_keeps_the_first_result(site):
    media = add_media(site, START)
    first, new = begin(site, START, media)
    publish(site, first, result(), START, lambda: START)
    assert begin(site, START, media) == (first, False)
    assert rows(site, "SELECT count(*) FROM batch") == [(1,)]
    assert new


def test_future_image_and_changed_layout(site):
    batch, _ = begin(site, START + MIN)
    with pytest.raises(JobFailed, match="future"):
        publish(site, batch, result(), START + MIN, lambda: START)
    fail(site, batch, "future_image")
    batch, _ = begin(site, START)
    add_layouts_again(site)
    with pytest.raises(JobFailed, match="layout_changed"):
        publish(site, batch, result(), START, lambda: START)


def add_layouts_again(con):
    from parking.layout import read_layout, save_layout

    from .helpers import ROOT

    save_layout(con, read_layout(ROOT / "layouts/demo-lot.json", "demo-lot"), "demo-lot")


def test_one_running_batch_per_site(site):
    begin(site, START)
    with pytest.raises(BatchBusy):
        begin(site, START + 1)
    assert busy(site)


def test_forgotten_stay_needs_two_empty_images_after_departure(site):
    site.execute("INSERT INTO visitor VALUES (1, 'h', 0)")
    site.execute(
        "INSERT INTO allocation (id, facility_id, bay_id, visitor_id, status, stay_min, held_ms, "
        "hold_expires_ms, checked_in_ms, departure_ms) "
        "VALUES ('a', 'demo-lot', 'A03', 1, 'active', 15, ?, ?, ?, ?)",
        (START, START + 5 * MIN, START, START + 15 * MIN),
    )

    def status():
        return site.execute("SELECT status FROM allocation").fetchone()[0]

    show(site, START + 10 * MIN, vacant=["A03"])
    show(site, START + 15 * MIN, vacant=["A03"])  # exactly at departure: not after it
    show(site, START + 20 * MIN, vacant=["A03"])
    assert status() == "active"
    show(site, START + 25 * MIN, uncertain=["A03"])
    show(site, START + 30 * MIN, vacant=["A03"])
    assert status() == "active"
    show(site, START + 35 * MIN, vacant=["A03"])
    assert status() == "closed_by_camera"
    assert snapshot(site, "demo-lot", START + 36 * MIN).offerable == ["A03"]


class Time:
    def __init__(self, ms):
        self.ms = ms

    def __call__(self):
        return self.ms


@pytest.fixture
def live(tmp_path, config):
    from dataclasses import replace

    settings = replace(config, mode="live")
    migrate(settings.db_path, "live")
    con = connect(settings.db_path, "live")
    add_layouts(con)
    con.execute("UPDATE facility SET is_open = 0 WHERE id = 'sample-two'")
    time = Time(START)
    seen = []

    def analyse(_, job, __):
        seen.append(job.media)
        return result(vacant=["A03"]), job.capture_ms

    def make(function=analyse):
        worker = Worker(settings, function, LiveClock(time), time)
        worker.start()
        return worker

    yield con, time, seen, make
    con.close()


@pytest.mark.parametrize("interval", [5, 10])
def test_exactly_one_run_per_interval(live, interval):
    con, time, seen, make = live
    con.execute("UPDATE facility SET interval_min = ?", (interval,))
    worker = make()
    step = interval * MIN
    for turn in range(3):
        slot = START + turn * step
        for extra in (0, 20_000):  # two images in one interval: only one run
            add_media(con, slot + extra)
        for second in range(30, interval * 60, 30):
            time.ms = slot + second * 1000
            worker.tick()
            if second == 120:  # a restart must not repeat the run
                worker.stop()
                worker = make()
    assert len(seen) == len(set(seen)) == 3
    assert rows(con, "SELECT count(*), count(DISTINCT slot_ms) FROM batch") == [(3, 3)]
    worker.stop()


def test_missing_images_and_stopped_worker_are_reported(live):
    con, time, seen, make = live
    worker = make()
    add_media(con, START)
    worker.tick()
    time.ms = START + 5 * MIN + 119_000
    assert worker.tick() == 0
    assert rows(con, "SELECT count(*) FROM batch") == [(1,)]
    time.ms += 1000
    worker.tick()
    worker.tick()
    time.ms = START + 30 * MIN  # the worker was not running for four intervals
    add_media(con, time.ms)
    worker.tick()
    assert rows(con, "SELECT status, reason FROM batch ORDER BY id") == [
        ("published", None),
        ("failed", "no_image"),
        ("failed", "missed_runs_4"),
        ("published", None),
    ]
    assert len(seen) == 2
    worker.stop()


def test_old_image_is_not_analysed_as_new(live):
    con, time, seen, make = live
    worker = make()
    add_media(con, START - 8 * MIN)
    worker.tick()
    assert seen == []
    worker.stop()


def test_long_job_does_not_overlap(live):
    con, time, seen, make = live
    refused = []

    def slow(_, job, __):
        time.ms += 11 * MIN  # longer than two intervals
        with pytest.raises(BatchBusy), write_tx(con):
            request_job(con, Job("demo-lot", job.media, START, START))
        refused.append(1)
        return result(), job.capture_ms

    worker = make(slow)
    add_media(con, START)
    assert worker.tick() == 1
    assert refused == [1]
    assert rows(con, "SELECT status FROM batch") == [("published",)]
    worker.stop()


def test_second_worker_is_refused_until_the_first_is_gone(live):
    con, time, _, make = live
    first = make()
    assert worker_alive(con, time.ms)
    with pytest.raises(LeaseHeld):
        make()
    begin(con, START)  # the first worker stops in the middle of a run
    time.ms += 60_000
    assert not worker_alive(con, time.ms)
    second = make()
    assert rows(con, "SELECT status, reason FROM batch") == [("failed", "interrupted")]
    with pytest.raises(LeaseHeld):
        first.tick()
    second.stop()


def test_faults_are_saved_and_the_worker_continues(live):
    con, time, _, make = live
    answers = iter([lambda: 1 / 0, lambda: (Result("camera_moved"), START), lambda: (result(), 1)])
    worker = make(lambda *_: next(answers)())
    for turn in range(3):
        time.ms = START + turn * 5 * MIN
        add_media(con, time.ms)
        worker.tick()
    assert rows(con, "SELECT status, reason FROM batch ORDER BY id") == [
        ("failed", "analysis_error"),
        ("failed", "camera_moved"),
        ("published", None),
    ]
    worker.stop()


def test_clock_moving_back_stops_publication(live):
    con, time, _, make = live

    def analyse(_, job, __):
        time.ms -= 10_000
        return result(vacant=BAYS), job.capture_ms

    time.ms = START + MIN
    worker = make(analyse)
    add_media(con, START)
    worker.tick()
    assert rows(con, "SELECT status, reason FROM batch") == [("failed", "clock_moved_back")]
    with pytest.raises(ClockError):
        worker.tick()
    worker.stop()


def test_reader_during_publication_never_sees_a_mix(site, config):
    """Alternate all-vacant and all-occupied batches while another connection reads."""
    show(site, START, vacant=BAYS)
    stop, seen = threading.Event(), set()

    def read():
        reader = connect(config.db_path, "test")
        while not stop.is_set():
            seen.add(snapshot(reader, "demo-lot", START + 60_000).count)
        reader.close()

    thread = threading.Thread(target=read)
    thread.start()
    for n in range(1, 40):
        show(site, START + n * 1000, vacant=BAYS if n % 2 else ())
    stop.set()
    thread.join()
    assert seen <= {0, 10}
    assert len(seen) == 2


def test_worker_waits_for_a_closed_one_and_refuses_a_running_one(con, config, monkeypatch, capsys):
    import parking.__main__ as program

    first = Worker(config)
    first.start()
    monkeypatch.setattr(program, "start_logs", lambda *_: None)
    monkeypatch.setattr(program.time, "sleep", lambda _: None)
    assert program.work(config) == 2  # the other one is still there after the wait
    assert "Waiting up to a minute" in capsys.readouterr().out
    monkeypatch.setattr(program.time, "sleep", lambda _: first.owner and first.stop())
    monkeypatch.setattr("parking.worker.Worker.loop", lambda self: self.stop())
    assert program.work(config) == 0
