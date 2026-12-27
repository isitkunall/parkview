"""Booking passes: one code per booking, seven clear answers, and nothing private in the QR."""

import re
import shutil
import sqlite3
from dataclasses import replace

import cv2
import numpy as np
import pytest

from parking import network, passes, replay
from parking.clock import ReplayClock
from parking.db import MIGRATIONS, connect, migrate
from parking.web import create_app

from .conftest import START
from .helpers import MIN, add_layouts, rows, show
from .test_access import LOCAL
from .test_bookings import Phone, now, wait
from .test_network import LINK, WIFI
from .test_pages import operator

SECRET = "k" * 40


@pytest.fixture
def site(con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02", "B04"])
    return con


@pytest.fixture
def app(config, site):
    return create_app(config, lambda: START)


def code_of(con):
    name = rows(con, "SELECT id FROM allocation ORDER BY rowid DESC LIMIT 1")[0][0]
    return passes.pass_code(SECRET, name)


def state(con, code):
    return passes.find_pass(con, SECRET, code, now(con)).state


def read_qr(svg):
    """Draws the QR squares again and reads them like a camera would."""
    size = int(re.search(r'viewBox="0 0 (\d+) ', svg).group(1))
    picture = np.full((size * 8, size * 8), 255, np.uint8)
    x = y = 0.0
    for word, numbers in re.findall(r"([Mmh])([-\d. ]+)", svg.split(' d="')[1].split('"')[0]):
        values = [float(n) for n in re.findall(r"-?\d*\.?\d+", numbers)]
        if word == "M":
            x, y = values
        elif word == "m":
            x, y = x + values[0], y + values[1]
        else:
            top = int((y - 0.5) * 8)
            picture[top : top + 8, int(x * 8) : int((x + values[0]) * 8)] = 0
            x += values[0]
    return cv2.QRCodeDetector().detectAndDecode(cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR))[0]


def test_code_is_short_clear_and_different_for_each_booking():
    codes = {passes.pass_code(SECRET, f"booking-{n}") for n in range(500)}
    assert len(codes) == 500
    assert all(re.fullmatch(r"[A-HJ-NP-Z2-9]{8}", c) for c in codes)
    assert passes.show_code("K7QM2XWP") == "K7QM-2XWP"
    assert passes.pass_code("z" * 40, "booking-1") not in codes
    for typed in ("k7qm-2xwp", " K7QM 2XWP ", f"{LINK}/pass/K7QM-2XWP"):
        assert passes.read_code(typed) == "K7QM2XWP"
    for wrong in ("", "K7QM", "K7QM-2XW0", "x" * 500, "K7QM-2XWP-9"):
        assert passes.read_code(wrong) is None


def test_every_state(site, app):
    one = Phone(app)
    held = one.hold()
    code = code_of(site)
    assert state(site, code) == "valid"
    found = passes.check_pass(site, SECRET, code, now(site))
    assert found.state == "valid" and found.allocation["bay_id"] == held["bay"]
    ReplayClock().advance(site, MIN)
    again = passes.check_pass(site, SECRET, code, now(site))
    assert (again.state, again.checked_ms) == ("already_checked", START)
    assert state(site, "ABCDEFGH") == "unknown"
    wait(site, 5)
    assert state(site, code) == "expired"


def test_cancelled_moved_and_ended(site, app):
    one = Phone(app)
    first = one.hold()
    code = code_of(site)
    one.post(f"/api/allocations/{first['allocation']}/cancel")
    assert state(site, code) == "cancelled"
    second = one.hold()
    code = code_of(site)
    new = one.post(f"/api/allocations/{second['allocation']}/taken").json
    assert new["bay"] and state(site, code) == "moved"
    assert state(site, code_of(site)) == "valid"
    one.arrive(new)
    code = code_of(site)
    assert state(site, code) == "valid"
    one.post(f"/api/allocations/{new['allocation']}/release")
    assert state(site, code) == "ended"


def test_only_a_valid_pass_is_recorded(site, app):
    one = Phone(app)
    first = one.hold()
    code = code_of(site)
    one.post(f"/api/allocations/{first['allocation']}/cancel")
    assert passes.check_pass(site, SECRET, code, now(site)).state == "cancelled"
    assert rows(site, "SELECT count(*) FROM pass_check") == [(0,)]


def test_owner_sees_the_pass(site, app):
    one = Phone(app)
    held = one.hold()
    code = passes.show_code(code_of(site))
    page = one.client.get(f"/pass/{code}", **LOCAL).text
    for words in (code, held["bay"], "Zone B", "B7 Demo Car Park", "10:05", "Show the route"):
        assert words in page
    assert "Another car can still park there" in page


def test_pass_link_on_another_phone_shows_no_booking(site, app):
    held = Phone(app).hold()
    code = passes.show_code(code_of(site))
    other = app.test_client()
    real = other.get(f"/pass/{code}", **LOCAL)
    invented = other.get("/pass/ABCD-EFGH", **LOCAL)
    assert real.status_code == invented.status_code == 200
    assert "This is a parking pass" in real.text
    for private in (held["bay"], held["allocation"], "10:05", "60 min", "Zone B"):
        assert private not in real.text
    # A stranger cannot learn whether a code exists.
    assert real.text.replace(code, "") == invented.text.replace("ABCD-EFGH", "")
    assert other.get("/pass/%3Cscript%3E", **LOCAL).status_code == 404


def test_qr_holds_only_the_link(config, site, monkeypatch):
    monkeypatch.setattr(network, "wifi_addresses", lambda: [WIFI])
    one = Phone(create_app(config, lambda: START))
    one.hold()
    code = passes.show_code(code_of(site))
    svg = re.search(r'<svg[^>]*class="qr".*?</svg>', one.client.get("/me", **LOCAL).text, re.S)
    assert read_qr(svg.group(0)) == code  # no phone link: only the code, never localhost
    linked = replace(config, public_base_url=LINK, allowed_hosts=("localhost", WIFI))
    second = Phone(create_app(linked, lambda: START))
    second.hold()
    code = passes.show_code(code_of(site))
    svg = re.search(r'<svg[^>]*class="qr".*?</svg>', second.client.get("/me", **LOCAL).text, re.S)
    assert read_qr(svg.group(0)) == f"{LINK}/pass/{code}"


def test_pass_code_cannot_change_a_booking(site, app):
    held = Phone(app).hold()
    code, other = passes.show_code(code_of(site)), Phone(app)
    for name in (code, held["allocation"]):
        for action in ("cancel", "release", "taken"):
            assert other.post(f"/api/allocations/{name}/{action}").status_code == 404
    assert rows(site, "SELECT status FROM allocation") == [("held",)]
    assert other.client.post(f"/pass/{code}", **LOCAL).status_code == 405


def test_guessing_codes_is_slowed(site, app):
    client = app.test_client()
    seen = [client.get(f"/pass/ABCD-EF{a}{b}", **LOCAL) for a in "GHJKLM" for b in "ABCDEFG"]
    assert seen[0].status_code == 200 and seen[-1].status_code == 429
    assert seen[-1].headers["Retry-After"]


def test_staff_link_from_a_pass(site, app):
    Phone(app).hold()
    code = passes.show_code(code_of(site))
    staff = app.test_client()
    operator(staff)
    page = staff.get(f"/pass/{code}", **LOCAL).text
    assert f"/operator/check?code={code}" in page


def test_migration_keeps_bookings(tmp_path):
    old = tmp_path / "old"
    old.mkdir()
    shutil.copy2(next(MIGRATIONS.glob("001_*.sql")), old)
    path = tmp_path / "parking.db"
    migrate(path, "test", old)
    con = sqlite3.connect(path, isolation_level=None)
    con.executescript(
        "INSERT INTO facility (id, name) VALUES ('x', 'X'); INSERT INTO bay (facility_id, id, zone)"
        " VALUES ('x', 'A01', 'A'); INSERT INTO visitor VALUES (1, 'h', 1); INSERT INTO allocation "
        "(id, facility_id, bay_id, visitor_id, status, stay_min, held_ms, hold_expires_ms) "
        "VALUES ('keep', 'x', 'A01', 1, 'held', 60, 1, 2);"
    )
    con.close()
    assert migrate(path, "test") == 1
    db = connect(path, "test")
    assert rows(db, "SELECT id, status FROM allocation") == [("keep", "held")]
    assert rows(db, "SELECT count(*) FROM pass_check") == [(0,)]
    db.close()
    assert (tmp_path / "before-002.db").exists()


def test_reset_removes_checks(site, app):
    Phone(app).hold()
    passes.check_pass(site, SECRET, code_of(site), now(site))
    replay.reset(site)
    assert rows(site, "SELECT count(*) FROM pass_check") == [(0,)]
