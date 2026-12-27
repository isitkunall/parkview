"""A real worker process is killed in the middle of a check."""

import subprocess
import sys
import time
from pathlib import Path

import pytest

from parking.availability import snapshot
from parking.batch import Job
from parking.clock import wall_ms
from parking.db import write_tx
from parking.keep import make_backup
from parking.worker import LEASE_MS, LeaseHeld, Worker, request_job

from .conftest import START
from .helpers import MIN, add_layouts, add_media, result, rows, show

SLOW = """
import sys, time
from pathlib import Path
from parking.config import Config
from parking.worker import Worker
def analyse(*_):
    print("started", flush=True)
    time.sleep(60)
worker = Worker(Config("test", Path(sys.argv[1]), "", 1, (), "", "", ""), analyse)
worker.scheduled = False
worker.start()
worker.tick()
"""


def test_killed_worker_leaves_the_old_result_and_a_new_one_continues(con, config):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    job = Job("demo-lot", add_media(con, START), START, START + 5 * MIN)
    with write_tx(con):
        request_job(con, job)
    child = subprocess.Popen(
        [sys.executable, "-c", SLOW, str(config.data_dir)],
        cwd=Path(__file__).parents[1],
        stdout=subprocess.PIPE,
        text=True,
    )
    try:
        assert child.stdout.readline().strip() == "started"
        assert rows(con, "SELECT status FROM batch ORDER BY id") == [("published",), ("running",)]
        copy = make_backup(config)  # a backup in the middle of a check is still complete
        assert (copy / "files.json").is_file()
    finally:
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(child.pid)], capture_output=True)
        child.wait(10)
        child.stdout.close()

    assert snapshot(con, "demo-lot", START).count == 2  # nothing half done is shown
    early = Worker(config, lambda *_: (result(["A01"]), START))
    with pytest.raises(LeaseHeld):
        early.start()
    early.con.close()

    later = wall_ms() + LEASE_MS  # the dead worker's minute is over
    began = time.perf_counter()
    new = Worker(config, lambda *_: (result(["A01"]), START + 1), wall=lambda: later)
    new.scheduled = False
    new.start()
    assert rows(con, "SELECT status, reason FROM batch ORDER BY id")[1] == ("failed", "interrupted")
    with write_tx(con):
        request_job(con, job)
    new.tick()
    assert time.perf_counter() - began < 5
    assert rows(con, "SELECT status FROM batch ORDER BY id DESC LIMIT 1")[0][0] == "published"
    assert rows(con, "PRAGMA integrity_check") == [("ok",)]
    new.stop()
