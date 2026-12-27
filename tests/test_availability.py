from itertools import product

import pytest

from parking.availability import Facts, bay_status, snapshot
from parking.clock import ReplayClock

from .conftest import START, add_hold
from .helpers import BAYS, MIN, add_layouts, rows, show


@pytest.fixture
def site(con):
    add_layouts(con)
    con.execute("INSERT INTO visitor VALUES (1, 'h', 0)")
    return con


def at(con, minutes, seconds=0):
    return snapshot(con, "demo-lot", START + minutes * MIN + seconds * 1000)


def table(f, now):
    """The 12 rows of docs/states.md, written separately from the program."""
    held = f.allocation == "held" and now < f.hold_expires_ms
    active = f.allocation == "active"
    recheck = max(
        f.recheck_after_ms or 0,
        f.hold_expires_ms if f.allocation == "held" and not held else 0,
    )
    for label, true in (
        ("closed", f.blocked or f.restricted),
        ("held", held),
        ("overdue", active and now >= f.departure_ms),
        ("ending_soon", active and now >= f.departure_ms - 10 * MIN),
        ("in_use", active),
        ("no_data", f.capture_ms is None),
        ("out_of_date", f.capture_ms is not None and now >= f.valid_until_ms),
        ("waiting", bool(recheck) and (f.capture_ms or 0) <= recheck),
        ("uncertain", f.observation == "uncertain"),
        ("occupied", f.observation == "occupied"),
        ("closed", not f.reachable),
    ):
        if true:
            return label
    return "available"


def test_every_combination_matches_the_table():
    now, tested, offered = START, 0, 0
    captures = [None, now - 8 * MIN, now - 7 * MIN, now - 7 * MIN + 1, now - 1, now]
    allocations = [(None, None, None)]
    allocations += [("held", now + d, None) for d in (-1, 0, 1)]
    allocations += [("active", None, now + d) for d in (0, 1, 10 * MIN, 10 * MIN + 1)]
    for blocked, restricted, reach, seen, capture, recheck, (kind, expires, departs) in product(
        (False, True),
        (False, True),
        (False, True),
        ("vacant", "occupied", "uncertain"),
        captures,
        (None, now - 5 * MIN, now - 1, now),
        allocations,
    ):
        f = Facts(
            blocked,
            restricted,
            reach,
            kind,
            expires,
            now - 60 * MIN,
            departs,
            recheck,
            seen if capture is not None else None,
            capture,
            None if capture is None else capture + 7 * MIN,
        )
        status, _ = bay_status(f, now)
        assert status == table(f, now), f
        tested += 1
        offered += status == "available"
    assert tested == 4608
    assert 0 < offered < 100


def test_no_image_and_time_limit(site):
    s = at(site, 0)
    assert (s.site_status, s.count, s.last_attempt) == ("unknown", None, "none")
    show(site, START, vacant=["A03", "B02"])
    s = at(site, 2)
    assert (s.site_status, s.count, s.zones) == ("available", 2, {"A": 1, "B": 1})
    assert s.valid_for_s == 300
    assert at(site, 6, 59).offerable == ["A03", "B02"]
    for late in (at(site, 7), at(site, 7, 1)):  # nothing changed but time
        assert (late.site_status, late.count, late.offerable) == ("unknown", None, [])
        assert late.bays["A03"][0] == "out_of_date"


def test_each_bay_is_counted_once(site):
    show(site, START, vacant=BAYS)
    add_hold(site, "one", "A01", 1, at=START)
    site.execute("UPDATE bay_state SET is_blocked = 1 WHERE bay_id = 'A02'")
    site.execute("UPDATE bay SET kind = 'restricted' WHERE id = 'A04'")
    s = at(site, 1)
    assert s.count == len(s.offerable) == 7 == sum(s.zones.values())
    assert [s.bays[b][0] for b in ("A01", "A02", "A04")] == ["held", "closed", "closed"]
    assert len(s.bays) == 10


def test_full_differs_from_not_confirmed(site):
    show(site, START)
    assert at(site, 1).site_status == "full"
    show(site, START + 5 * MIN, uncertain=["A01"])
    s = at(site, 6)
    assert (s.site_status, s.count) == ("none_confirmed", 0)
    site.execute("UPDATE facility SET is_open = 0")
    assert at(site, 6).site_status == "closed"


def test_ended_hold_waits_for_a_newer_image_without_clean_up(site):
    show(site, START, vacant=["A03"])
    add_hold(site, "one", "A03", 1, at=START + MIN)
    assert at(site, 5, 59).bays["A03"][0] == "held"
    assert at(site, 6).bays["A03"][0] == "waiting"
    show(site, START + 6 * MIN, vacant=["A03"])  # taken at the exact end: not newer
    assert at(site, 6, 5).bays["A03"][0] == "waiting"
    show(site, START + 6 * MIN + 1, vacant=["A03"])
    assert at(site, 6, 5).bays["A03"][0] == "available"


def test_closed_lane_hides_unreachable_bays(site):
    show(site, START, vacant=BAYS)
    site.execute("UPDATE lane SET is_open = 0 WHERE from_node = 'P3' AND to_node = 'P4'")
    s = at(site, 1)
    assert s.bays["A04"][0] == s.bays["A05"][0] == "closed"
    assert s.count == 8


def test_sites_do_not_mix(site):
    show(site, START, vacant=BAYS)
    other = snapshot(site, "sample-two", START + MIN)
    assert (other.site_status, list(other.bays)) == ("unknown", ["C01", "C02", "C03"])
    assert snapshot(site, "nowhere", START) is None


def test_endpoint(site, config):
    from parking.web import create_app

    show(site, START, vacant=["A03"])
    ReplayClock().advance(site, 2 * MIN)
    client = create_app(config).test_client()
    body = client.get("/api/f/demo-lot/availability", base_url="http://localhost").json
    assert body["observed_at"] == "2026-12-26T04:30:00Z"
    assert body["valid_until"] == "2026-12-26T04:37:00Z"
    assert (body["count"], body["valid_for_seconds"], body["mode"]) == (1, 300, "test")
    assert {"id": "A03", "zone": "A", "status": "available", "note": None} in body["bays"]
    for private in ("score", "stored", "media", "visitor"):
        assert private not in str(body)
    route = client.get("/api/f/demo-lot/route", base_url="http://localhost").json["route"]
    assert (route["bay"], route["metres"]) == ("A03", 17)
    ReplayClock().advance(site, 5 * MIN)
    late = client.get("/api/f/demo-lot/route", base_url="http://localhost").json
    assert (late["route"], late["reason"]) == (None, "unknown")
    missing = client.get("/api/f/nowhere/availability", base_url="http://localhost")
    assert missing.status_code == 404
    assert rows(site, "SELECT count(*) FROM batch") == [(1,)]  # reading runs no analysis
