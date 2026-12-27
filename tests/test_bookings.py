"""Two separate browsers and a car park where chosen bays are empty."""

import re
import threading

import pytest

from parking import bookings
from parking.availability import snapshot
from parking.clock import ReplayClock, to_iso
from parking.common import ApiError
from parking.db import connect
from parking.web import create_app

from .conftest import START
from .helpers import MIN, add_layouts, rows, show
from .test_access import LOCAL
from .test_pages import operator, text


class Phone:
    """One browser that uses the API, like a real client."""

    count = 0

    def __init__(self, app):
        self.client = app.test_client()
        self.token = self.read_token()

    def read_token(self, path="/me"):
        page = self.client.get(path, **LOCAL).text
        return re.search(r'name="token" value="(\w+)"', page).group(1)

    def send(self, path, body=None, key=None):
        Phone.count += 1
        headers = {
            "X-CSRF-Token": self.token,
            "Idempotency-Key": key or f"test-key-{Phone.count:012}",
        }
        reply = self.client.post(f"/api{path}", json=body or {}, headers=headers, **LOCAL)
        self.error = (reply.json.get("error") or {}).get("code")
        self.message = (reply.json.get("error") or {}).get("message")
        self.status = reply.status_code
        return reply.json

    def hold(self, stay=60, key=None, **extra):
        return self.send("/f/demo-lot/holds", {"stay_minutes": stay, **extra}, key)

    def do(self, booking, action, body=None, key=None):
        return self.send(f"/allocations/{booking['allocation']}/{action}", body, key)

    def arrive(self, booking, key=None):
        return self.do(booking, "check-in", {"expected_version": booking["version"]}, key)

    def ask(self, minutes=20, stay=60, key=None, site="demo-lot"):
        body = {"window_start": to_iso(START + minutes * MIN), "stay_minutes": stay}
        return self.send(f"/f/{site}/requests", body, key)


@pytest.fixture
def site(con):
    add_layouts(con)
    show(con, START, vacant=["B02"])  # exactly one empty bay
    return con


@pytest.fixture
def app(config, site):
    return create_app(config, lambda: START)


@pytest.fixture
def one(app):
    return Phone(app)


@pytest.fixture
def two(app):
    return Phone(app)


def wait(con, minutes, seconds=0):
    ReplayClock().advance(con, minutes * MIN + seconds * 1000)


def now(con):
    return ReplayClock().now(con)


def bay(con, name="B02"):
    return snapshot(con, "demo-lot", now(con)).bays[name][0]


def owners(con):
    return rows(con, "SELECT count(*) FROM allocation WHERE status IN ('held', 'active')")[0][0]


# ---- 050 hold ------------------------------------------------------------


def test_last_bay_goes_to_one_phone_and_retry_is_safe(site, one, two):
    first = one.hold(key="same-key-000000001")
    assert (one.status, first["bay"], first["status"]) == (201, "B02", "held")
    assert first["hold_expires"] == to_iso(START + 5 * MIN)
    assert first["route"]["steps"][0] == "At the junction turn right into Zone B."
    assert "held for you in this app until 10:05" in first["message"]
    assert "Another car can still park there" in first["message"]
    two.hold(seen_version=0)
    assert (two.status, two.error) == (409, "no_space")
    assert "just taken" in two.message and "10:05" in two.message
    assert one.hold(key="same-key-000000001") == first
    one.hold(stay=30, key="same-key-000000001")
    assert one.error == "key_reused"
    one.hold()
    assert one.error == "already_active"
    assert owners(site) == 1
    assert snapshot(site, "demo-lot", START).count == 0


@pytest.mark.parametrize("bays", [["B02"], ["A01", "B02", "B03"]])
def test_parallel_race(site, config, bays):
    """Eight connections at the same moment, as with real phones."""
    show(site, START + 1, vacant=bays)
    gate, got = threading.Barrier(8), []

    def go(n):
        con = connect(config.db_path, "test")
        gate.wait()
        try:
            _, answer = bookings.once(
                con,
                f"visitor-{n}",
                "k" * 16,
                {},
                START + 1,
                lambda who: bookings.hold(con, who, "demo-lot", 60, START + 1),
            )
            got.append(answer["bay"])
        except ApiError as error:
            got.append(error.code)
        con.close()

    threads = [threading.Thread(target=go, args=(n,)) for n in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(got) == sorted(bays + ["no_space"] * (8 - len(bays)))
    assert owners(site) == len(bays)


def test_double_tap_in_parallel_gives_one_hold(site, config):
    show(site, START + 1, vacant=["A01", "B02"])
    gate, got = threading.Barrier(4), []

    def go():
        con = connect(config.db_path, "test")
        gate.wait()
        got.append(
            bookings.once(
                con,
                "one",
                "k" * 16,
                {},
                START + 1,
                lambda who: bookings.hold(con, who, "demo-lot", 60, START + 1),
            )
        )
        con.close()

    threads = [threading.Thread(target=go) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(got) == 4 and all(g == got[0] for g in got)
    assert owners(site) == 1


@pytest.mark.parametrize("stay", [14, 241, 0, -5, 60.5, "60", True, None])
def test_bad_minutes(site, one, stay):
    one.hold(stay=stay)
    assert (one.status, one.error) == (400, "invalid_input")
    assert "stay_minutes" in one.message
    assert owners(site) == 0


def test_unknown_fields_and_missing_key(site, one):
    one.hold(zone="A")
    assert one.status == 400
    one.hold(key="short")
    assert one.status == 400
    reply = one.client.post("/api/f/demo-lot/holds", json={"stay_minutes": 60}, **LOCAL)
    assert reply.status_code == 403
    assert owners(site) == 0


def test_old_offer_is_refused(site, one):
    wait(site, 7)
    one.hold()
    assert one.error == "no_space" and "unknown" in one.message
    site.execute("UPDATE facility SET is_open = 0")
    one.hold()
    assert one.error == "site_closed"
    one.send("/f/nowhere/holds", {"stay_minutes": 60})
    assert one.status == 404
    assert owners(site) == 0


def test_another_session_cannot_manage_it(site, one, two):
    held = one.hold()
    for action in ("release", "cancel", "taken"):
        two.do(held, action)
        assert two.status == 404
    two.arrive(held)
    assert two.status == 404
    two.do(held, "extend", {"add_minutes": 15, "expected_version": 1})
    assert two.status == 404
    assert "B02 is held" not in text(two.client, "/me")[0]
    assert rows(site, "SELECT status, version FROM allocation") == [("held", 1)]


def test_hold_limit(site, one):
    for n in range(6):
        show(site, now(site) + 1, vacant=["B02"])
        wait(site, 0, 1)
        held = one.hold()
        assert one.status == 201, n
        one.do(held, "cancel")
    show(site, now(site) + 1, vacant=["B02"])
    wait(site, 0, 1)
    one.hold()
    assert one.error == "slow_down"


# ---- 082 choose the bay (D-016) ------------------------------------------


def test_chosen_bay_is_held(site, one, two):
    show(site, START + 1, vacant=["A03", "B02", "B05"])
    wait(site, 0, 1)
    held = one.hold(bay="B05")  # not the nearest
    assert (one.status, held["bay"]) == (201, "B05")
    assert held["route"]["steps"][-1] == "B05 is the fifth bay on your left."
    assert two.hold()["bay"] == "B02"  # nobody named: the nearest, as before


def test_taken_bay_is_refused_not_swapped(site, one, two):
    show(site, START + 1, vacant=["A03", "B02"])
    wait(site, 0, 1)
    one.hold(bay="A03")
    two.hold(bay="A03", seen_version=0)
    assert (two.status, two.error) == (409, "bay_taken")
    assert "A03" in two.message and "another bay" in two.message
    assert owners(site) == 1


def test_uncertain_old_closed_bays_refused(site, one):
    show(site, START + 1, vacant=["A03", "A04"], uncertain=["B02"])
    wait(site, 0, 1)
    site.execute("UPDATE bay_state SET is_blocked = 1 WHERE bay_id = 'A04'")
    for name in ("A01", "B02", "A04"):
        one.hold(bay=name)
        assert (one.status, one.error) == (409, "bay_taken"), name
    wait(site, 7)
    one.hold(bay="A03")
    assert one.error == "no_space" and "unknown" in one.message
    assert owners(site) == 0


@pytest.mark.parametrize(("name", "status"), [("Z99", 404), ("", 404), (5, 400), ("x" * 99, 400)])
def test_unknown_bay_is_refused(site, one, name, status):
    one.hold(bay=name)
    assert one.status == status and owners(site) == 0


def test_same_key_other_bay_is_refused(site, one):
    show(site, START + 1, vacant=["A03", "B02"])
    wait(site, 0, 1)
    first = one.hold(bay="A03", key="same-key-000000002")
    assert one.hold(bay="A03", key="same-key-000000002") == first
    one.hold(bay="B02", key="same-key-000000002")
    assert one.error == "key_reused" and owners(site) == 1


def test_twenty_visitors_one_chosen_bay(site, config):
    show(site, START + 1, vacant=["A03", "B02"])
    gate, got = threading.Barrier(20), []

    def go(n):
        con = connect(config.db_path, "test")
        gate.wait()
        try:
            _, answer = bookings.once(
                con,
                f"visitor-{n}",
                "k" * 16,
                {},
                START + 1,
                lambda who: bookings.hold(con, who, "demo-lot", 60, START + 1, bay="A03"),
            )
            got.append(answer["bay"])
        except ApiError as error:
            got.append(error.code)
        con.close()

    threads = [threading.Thread(target=go, args=(n,)) for n in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(got) == ["A03"] + ["bay_taken"] * 19
    assert owners(site) == 1


# ---- 051 expired and cancelled -------------------------------------------


def test_expired_hold_needs_a_newer_image(site, config, one, two):
    held = one.hold()
    wait(site, 4, 59)
    assert bay(site) == "held"
    wait(site, 0, 1)
    assert bay(site) == "waiting"
    assert "Your hold ended at 10:05" in text(one.client, "/me")[0]
    one.arrive(held)
    assert (one.status, one.error) == (410, "expired")
    two.hold()
    assert two.error == "no_space"
    # The same after a restart: a new process, and the clean-up has now run.
    from parking.worker import Worker

    worker = Worker(config, wall=lambda: START)
    worker.start()
    worker.tick()
    worker.stop()
    assert rows(site, "SELECT status, ended_ms FROM allocation") == [("expired", START + 5 * MIN)]
    again = Phone(create_app(config, lambda: START))
    again.hold()
    assert again.error == "no_space"
    show(site, START + 5 * MIN, vacant=["B02"])
    assert bay(site) == "waiting"  # taken at the exact end, not after it
    show(site, START + 5 * MIN + 1, vacant=["B02"])
    assert again.hold()["bay"] == "B02"


def test_cancel_twice(site, one, two):
    held = one.hold()
    wait(site, 1)
    assert one.do(held, "cancel")["status"] == "cancelled"
    assert one.do(held, "cancel")["status"] == "cancelled"
    assert one.status == 200
    assert bay(site) == "waiting"
    two.hold()
    assert two.error == "no_space"
    one.arrive(held)
    assert one.error == "wrong_state"
    assert rows(site, "SELECT ended_ms FROM allocation") == [(START + MIN,)]


# ---- 052 check in --------------------------------------------------------


def test_stay_and_orange_time(site, one):
    held = one.hold(stay=30)
    wait(site, 1)
    stay = one.arrive(held, key="arrive-key-000001")
    assert (stay["status"], stay["departure"]) == ("active", to_iso(START + 31 * MIN))
    assert one.arrive(held, key="arrive-key-000001") == stay
    one.arrive(held)
    assert one.error == "wrong_state"
    page = text(one.client, "/me")[0]
    assert "In use" in page and "not yet seen by camera" in page and "your estimate" in page
    wait(site, 20)
    show(site, now(site) - 1000)
    assert bay(site) == "ending_soon"
    page = text(one.client, "/me")[0]
    assert "Ending soon" in page and "within 10 minutes" in page
    wait(site, 9, 59)
    assert bay(site) == "ending_soon"
    wait(site, 0, 1)
    assert bay(site) == "overdue"
    wait(site, 600)
    assert bay(site) == "overdue"  # time never frees it
    assert owners(site) == 1


def test_stay_without_an_image_is_unconfirmed(site, one):
    one.arrive(one.hold())
    wait(site, 1)
    show(site, now(site), vacant=["B02"])
    s = snapshot(site, "demo-lot", now(site))
    assert s.bays["B02"] == ("in_use", "Camera shows empty")
    assert s.offerable == []


# ---- 053 extend ----------------------------------------------------------


def test_extend_clears_orange(site, one, two):
    stay = one.arrive(one.hold(stay=15))
    wait(site, 6)
    assert bay(site) == "ending_soon"
    body = {"add_minutes": 15, "expected_version": stay["version"]}
    longer = one.do(stay, "extend", body, key="extend-key-000001")
    assert longer["departure"] == to_iso(START + 30 * MIN)
    assert bay(site) == "in_use"
    assert one.do(stay, "extend", body, key="extend-key-000001") == longer
    one.do(stay, "extend", body)  # a second screen with the old version
    assert one.error == "version_changed"
    for add in (4, 121, 0, "15", None):
        one.do(stay, "extend", {"add_minutes": add, "expected_version": longer["version"]})
        assert one.error == "invalid_input"
    two.do(stay, "extend", {"add_minutes": 15, "expected_version": longer["version"]})
    assert two.status == 404
    assert rows(site, "SELECT departure_ms, stay_min FROM allocation") == [(START + 30 * MIN, 30)]


def test_extension_limits(site, one):
    stay = one.arrive(one.hold(stay=240))
    stay = one.do(stay, "extend", {"add_minutes": 118, "expected_version": stay["version"]})
    one.do(stay, "extend", {"add_minutes": 5, "expected_version": stay["version"]})
    assert one.error == "invalid_input" and "360" in one.message
    assert rows(site, "SELECT stay_min FROM allocation") == [(358,)]


def test_late_extension_must_reach_the_future(site, one):
    stay = one.arrive(one.hold(stay=15))
    wait(site, 35)
    body = {"add_minutes": 20, "expected_version": stay["version"]}
    one.do(stay, "extend", body)
    assert one.error == "invalid_input" and "more than 20" in one.message
    one.do(stay, "extend", body | {"add_minutes": 40})
    assert one.status == 200 and bay(site) == "in_use"


# ---- 054 release ---------------------------------------------------------


def test_release_needs_the_right_image(site, one, two):
    stay = one.arrive(one.hold())
    wait(site, 10)
    left = now(site)
    done = one.do(stay, "release")
    assert done["status"] == "released"
    assert "Thank you" in text(one.client, "/me")[0]
    wait(site, 1)
    assert one.do(stay, "release")["version"] == done["version"]
    assert rows(site, "SELECT ended_ms FROM allocation") == [(left,)]
    show(site, left - 1000, vacant=["B02"])  # a late image from before the release
    assert bay(site) == "waiting"
    show(site, left, vacant=["B02"])
    assert bay(site) == "waiting"
    show(site, left + 1)
    assert bay(site) == "occupied"
    two.hold()
    assert two.error == "no_space"
    show(site, left + 2, vacant=["B02"])
    assert two.hold()["bay"] == "B02"


# ---- 055 plan ahead ------------------------------------------------------


def test_request_does_not_hold_a_bay(site, one, two):
    plan = one.ask(key="request-key-00001")
    assert (one.status, plan["status"]) == (201, "pending")
    assert "does not reserve" in plan["message"] and len(plan["code"]) == 10
    assert one.ask(key="request-key-00001") == plan  # the lost reply can be read again
    stored = "\n".join(site.iterdump())
    assert plan["code"] not in stored
    assert snapshot(site, "demo-lot", START).count == 1
    assert two.hold()["bay"] == "B02"
    page = text(one.client, "/me")[0]
    assert "does not reserve a space" in page and plan["code"] not in page


@pytest.mark.parametrize("minutes", [-60, 0, 14, 24 * 60 + 1])
def test_bad_windows(site, one, minutes):
    one.ask(minutes)
    assert one.error == "invalid_input" and "window_start" in one.message
    assert rows(site, "SELECT count(*) FROM advance_request") == [(0,)]


def test_window_edges_and_request_limit(site, one):
    for minutes in (15, 24 * 60, 60):
        one.ask(minutes)
        assert one.status == 201
    one.ask(90)
    assert one.error == "already_active"
    one.send("/f/demo-lot/requests", {"window_start": "tomorrow", "stay_minutes": 60})
    assert one.error == "bad_time"


def test_recover_and_owner_only_cancel(site, one, two):
    plan = one.ask()
    path = f"/requests/{plan['request']}/cancel"
    two.send(path)
    assert two.status == 404
    two.send("/requests/recover", {"code": "ABCDEFGHJK"})
    assert two.status == 404
    spaced = f"{plan['code'][:5].lower()} {plan['code'][5:]}"
    assert two.send("/requests/recover", {"code": spaced})["request"] == plan["request"]
    one.send(path)
    assert one.status == 404  # moved to the other browser
    assert two.send(path)["status"] == "cancelled"
    assert two.send(path)["status"] == "cancelled"


def test_request_stays_with_its_site(site, one):
    plan = one.ask(site="sample-two")
    wait(site, 20)
    show(site, now(site), vacant=["B02"])
    one.send(f"/requests/{plan['request']}/redeem")
    assert one.error == "no_space"  # the other site has a bay, but it is not used
    assert owners(site) == 0


# ---- 056 use a request ---------------------------------------------------


def test_early_valid_and_repeated_use(site, one):
    plan = one.ask(20, stay=45)
    path = f"/requests/{plan['request']}/redeem"
    wait(site, 14, 59)
    show(site, now(site), vacant=["B02"])
    one.send(path)
    assert one.error == "outside_window" and "10:15" in one.message
    wait(site, 0, 1)
    held = one.send(path, key="redeem-key-000001")
    assert (one.status, held["bay"]) == (201, "B02")
    assert one.send(path, key="redeem-key-000001") == held
    one.send(path)
    assert one.error == "wrong_state"
    assert rows(site, "SELECT status, allocation_id FROM advance_request") == [
        ("used", held["allocation"])
    ]
    assert rows(site, "SELECT stay_min FROM allocation") == [(45,)]


def test_late_use_and_no_space_keeps_the_request(site, one):
    plan = one.ask(20)
    path = f"/requests/{plan['request']}/redeem"
    wait(site, 25)
    one.send(path)
    assert one.error == "no_space"
    assert rows(site, "SELECT status FROM advance_request") == [("pending",)]
    wait(site, 25)
    show(site, now(site), vacant=["B02"])
    one.send(path)
    assert (one.status, one.error) == (410, "expired")
    assert owners(site) == 0


def test_direct_and_advance_at_the_same_time(site, config, one):
    plan = one.ask(20)
    wait(site, 20)
    at = now(site)
    show(site, at, vacant=["B02"])
    owner = one.client.get_cookie("pv").value
    gate, got = threading.Barrier(2), []

    def go(token, action):
        con = connect(config.db_path, "test")
        gate.wait()
        try:
            got.append(bookings.once(con, token, "k" * 16, {}, at, lambda who: action(con, who))[0])
        except ApiError as error:
            got.append(error.code)
        con.close()

    threads = [
        threading.Thread(target=go, args=args)
        for args in (
            (owner, lambda con, who: bookings.redeem(con, who, plan["request"], at)),
            ("walk-in", lambda con, who: bookings.hold(con, who, "demo-lot", 60, at)),
        )
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(map(str, got)) == ["201", "no_space"]
    assert owners(site) == 1


# ---- 057 bay taken -------------------------------------------------------


def test_taken_bay_moves_the_visitor(site, one, two):
    show(site, START + 1, vacant=["B02", "B03"])
    wait(site, 0, 1)
    held = one.hold()
    assert held["bay"] == "B02"
    new = one.do(held, "taken", key="taken-key-0000001")
    assert new["bay"] == "B03" and "B02 is taken. Go to B03." in new["message"]
    assert new["route"]["path"][0] == "Q2"  # from where the driver is now
    assert one.do(held, "taken", key="taken-key-0000001") == new
    assert rows(site, "SELECT bay_id, status FROM allocation ORDER BY rowid") == [
        ("B02", "moved"),
        ("B03", "held"),
    ]
    assert bay(site) == "waiting"
    two.hold()
    assert two.error == "no_space"
    gone = one.do(new, "taken")  # never sent back to B02
    assert gone["bay"] is None and "exit arrow" in gone["message"]
    assert "exit arrow" in text(one.client, "/me")[0]
    assert owners(site) == 0


def test_only_an_arriving_visitor_can_report(site, one):
    stay = one.arrive(one.hold())
    wait(site, 4, 59)
    one.do(stay, "taken")
    assert one.status == 200
    show(site, now(site) + 1, vacant=["B02"])
    wait(site, 0, 1)
    stay = one.arrive(one.hold())
    wait(site, 5)
    one.do(stay, "taken")
    assert one.error == "wrong_state"
    assert owners(site) == 1


def test_old_alternative_is_not_used(site, one):
    show(site, START + 1, vacant=["B02", "B03"])
    wait(site, 3)
    held = one.hold()
    wait(site, 4, 1)  # the image is now too old
    new = one.do(held, "taken")
    assert new["bay"] is None and owners(site) == 0


def test_two_visitors_reassigned_to_one_bay(site, config, one, two):
    show(site, START + 1, vacant=["A01", "B02", "B03"])
    wait(site, 0, 1)
    held = [one.hold(), two.hold()]
    assert [h["bay"] for h in held] == ["A01", "B02"]
    at, gate, got = now(site), threading.Barrier(2), []

    def go(phone, booking):
        con = connect(config.db_path, "test")
        gate.wait()
        token = phone.client.get_cookie("pv").value
        got.append(
            bookings.once(
                con,
                token,
                "k" * 16,
                {},
                at,
                lambda who: bookings.taken(con, who, booking["allocation"], at),
            )[1]["bay"]
        )
        con.close()

    threads = [
        threading.Thread(target=go, args=pair) for pair in zip((one, two), held, strict=True)
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert sorted(got, key=str) == ["B03", None]
    assert owners(site) == 1


def test_conflicting_image_warns_without_guessing(site, one):
    one.hold()
    wait(site, 1)
    show(site, now(site))
    page = text(one.client, "/me")[0]
    assert "shows a car in B02. It may be yours" in page
    assert rows(site, "SELECT status FROM allocation") == [("held",)]


def test_operator_can_end_a_stay(site, one, app):
    stay = one.arrive(one.hold())
    staff = app.test_client()
    token = operator(staff)
    path = f"/operator/allocations/{stay['allocation']}/end"
    assert one.client.post(path, **LOCAL).status_code == 401
    data = {"token": token, "reason": ""}
    assert staff.post(path, data=data, **LOCAL).status_code == 400
    data["reason"] = "lost phone"
    assert staff.post(path, data=data, **LOCAL).status_code == 303
    assert staff.post(path, data=data, **LOCAL).status_code == 409
    assert bay(site) == "waiting" and owners(site) == 0
    assert rows(site, "SELECT detail FROM audit WHERE action = 'end_stay'") == [
        ("B02: lost phone",)
    ]


# ---- everything through the pages, without scripts ------------------------


def fill(client, path, action, **values):
    """Submit the form on a page whose address ends with `action`."""
    page = client.get(path, **LOCAL).text
    form = re.search(rf'<form[^>]*action="([^"]*{action})"[^>]*>(.*?)</form>', page, re.S)
    assert form, f"no form for {action} on {path}"
    fields = dict(re.findall(r'name="(\w+)"[^>]*? value="([^"]*)"', form.group(2)))
    return client.post(form.group(1), data=fields | values, follow_redirects=True, **LOCAL)


def test_full_visit_with_plain_forms(site, app):
    client = app.test_client()
    page = fill(client, "/f/demo-lot", "holds", stay_minutes="20").text
    assert "Held for you until 10:05" in page and "second bay on your left" in page
    assert "B02</strong> is held for you" in client.get("/f/demo-lot", **LOCAL).text
    assert "Your planned end" in fill(client, "/me", "check-in").text
    refused = fill(client, "/me", "extend", add_minutes="3")
    assert refused.status_code == 400 and 'id="problem"' in refused.text
    assert "10:35" in fill(client, "/me", "extend", add_minutes="15").text
    assert "Thank you" in fill(client, "/me", "release").text
    second = app.test_client()
    page = second.get("/f/demo-lot", **LOCAL).text
    assert "Hold a space" not in page and "No spaces confirmed" in page
    receipt = fill(second, "/f/demo-lot/request", "requests").text
    assert "not a reservation" in receipt
    code = re.search(r'class="bay">(\w{10})<', receipt).group(1)
    assert code not in second.get("/me", **LOCAL).text
    third = app.test_client()
    assert "Plan to visit" in fill(third, "/me", "recover", code=code).text
    assert "You can use this from" in third.get("/me", **LOCAL).text
    fill(third, "/me", "cancel")
    assert "no booking" in third.get("/me", **LOCAL).text


def test_losing_visitor_sees_the_reason_on_the_page(site, app):
    first, second = app.test_client(), app.test_client()
    page = second.get("/f/demo-lot", **LOCAL).text  # opened while a space was shown
    fields = dict(re.findall(r'type="hidden" name="(\w+)" value="([^"]*)"', page))
    fill(first, "/f/demo-lot", "holds")
    reply = second.post("/f/demo-lot/holds", data=fields | {"stay_minutes": "60"}, **LOCAL)
    assert reply.status_code == 409
    assert "That space was just taken" in reply.text and "Full" in reply.text
