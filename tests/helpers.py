"""Builds real records with a stand-in for picture analysis."""

import json
import threading
from contextlib import contextmanager, suppress
from itertools import count
from pathlib import Path

from waitress import create_server

from parking.batch import Job, claim, publish
from parking.db import write_tx
from parking.layout import read_layout, save_layout
from parking.vision import BayResult, Result

ROOT = Path(__file__).parents[1]
MIN = 60_000
BAYS = [f"{z}0{n}" for z in "AB" for n in range(1, 6)]
_number = count(1)


def add_layouts(con):
    for site in ("demo-lot", "sample-two"):
        data = read_layout(ROOT / "layouts" / f"{site}.json", site)
        con.execute("DELETE FROM bay_state WHERE facility_id = ?", (site,))
        con.execute("DELETE FROM bay WHERE facility_id = ?", (site,))
        save_layout(con, data, site)


def result(vacant=(), uncertain=()):
    return Result(
        "",
        {
            b: BayResult(
                "vacant" if b in vacant else "uncertain" if b in uncertain else "occupied", 0.1, "t"
            )
            for b in BAYS
        },
        0.0,
    )


def add_media(con, at, site="demo-lot", kind="still"):
    n = next(_number)
    return con.execute(
        "INSERT INTO media (facility_id, kind, source, sha256, stored_name, original_capture_ms, "
        "received_ms) VALUES (?, ?, 'operator', ?, ?, ?, ?)",
        (site, kind, f"h{n}", f"n{n}", at, at),
    ).lastrowid


def show(con, at, vacant=(), uncertain=()):
    """Publish one full batch captured at this time."""
    with write_tx(con):
        batch, _ = claim(con, Job("demo-lot", add_media(con, at), at, at))
    return publish(con, batch, result(vacant, uncertain), at, lambda: at)


def rows(con, sql, *args):
    return [tuple(r) for r in con.execute(sql, args)]


def dump(value):
    return json.dumps(value, sort_keys=True)


@contextmanager
def service(app):
    """The real web server on a free port. Gives its address."""
    server = create_server(app, host="127.0.0.1", port=0, threads=4)

    def run():
        with suppress(OSError):  # its socket is closed under it at the end of the test
            server.run()

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    yield f"http://localhost:{server.effective_port}"
    server.close()
    thread.join(5)
