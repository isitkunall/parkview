"""Whole journeys in a real browser (Edge), with the real service, worker and detector.

Photos are drawn, the database is disposable and time is simulated by the replay.
"""

import json
import re

import pytest
from playwright.sync_api import expect, sync_playwright

from parking.replay import load_scenario
from parking.web import create_app

from .conftest import PASSPHRASE
from .helpers import rows, service
from .test_replay import demo  # noqa: F401 - shared fixture

STEPS = [
    {"file": "p0.png"},  # 10:00 both bays empty
    {"file": "p1.png"},  # 10:05 a car in A03
    {"file": "p4.png"},  # 10:10 cars in both
    {"file": "p2.png", "change": "camera_moved"},  # 10:15 check fails
    {"file": "p3.png"},  # 10:20 both empty again
]


@pytest.fixture(scope="module")
def edge():
    with sync_playwright() as play:
        browser = play.chromium.launch(channel="msedge")
        yield browser
        browser.close()


@pytest.fixture
def lot(demo, edge):  # noqa: F811
    con, worker, settings, media, folder = demo
    plan = {"facility": "demo-lot", "start": "2026-12-26T10:00:00+05:30", "interval_min": 5}
    (folder / "plan.json").write_text(json.dumps(plan | {"steps": STEPS}))
    load_scenario(con, settings, media, folder / "plan.json")
    with service(create_app(settings)) as base:
        lot = Lot(con, worker, edge, base)
        yield lot
        lot.close()


class Lot:
    def __init__(self, con, worker, edge, base):
        self.con, self.worker, self.edge, self.base = con, worker, edge, base
        self.contexts = []

    def person(self, path, timed=False, **options):
        """A new isolated browser session."""
        context = self.edge.new_context(base_url=self.base, **options)
        context.set_default_timeout(8000)
        self.contexts.append(context)
        page = context.new_page()
        page.errors = []
        page.on("pageerror", lambda error: page.errors.append(str(error)))
        if timed:
            page.clock.install()
        page.goto(path)
        return page

    def close(self):
        for context in self.contexts:
            for page in context.pages:
                assert page.errors == []
            context.close()

    def operator(self):
        page = self.person("/operator/login")
        page.get_by_label("Passphrase").fill(PASSPHRASE)
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Operator", exact=True)).to_be_visible()
        return page

    def next(self, page):
        page.get_by_role("button", name="Next snapshot").click()
        expect(page.get_by_role("status").first).to_contain_text("next snapshot")
        self.worker.tick()
        # The page reloads by itself while a check is running.
        expect(page.get_by_text("Image checks: ready")).to_be_visible()

    def api(self, page, path="availability"):
        return page.request.get(f"/api/f/demo-lot/{path}").json()

    def check(self, sign, phone, words, count, **bays):
        """Sign, phone, API and list of bays must all say the same."""
        sign.reload()
        phone.goto("/f/demo-lot")
        expect(sign.locator(".answer")).to_contain_text(words)
        expect(phone.locator("main")).to_contain_text(words)
        data = self.api(phone)
        assert data["count"] == count
        labels = {b["id"]: b["status"] for b in data["bays"]}
        assert labels == bays
        phone.get_by_text("All bays as a list").click()
        for bay, status in bays.items():
            badge = phone.locator("details li", has_text=bay).locator(".badge")
            expect(badge).to_have_class(re.compile(f"s-{status}"))
        return (words, count, *bays.values())

    def saved(self):
        return rows(self.con, "SELECT bay_id, status FROM allocation ORDER BY rowid")


def press(page, name):
    page.get_by_role("button", name=name).click()


def journey(lot, staff):
    """One full demonstration. Returns what was seen, for comparison with a second run."""
    seen = []
    sign = lot.person("/f/demo-lot/sign", viewport={"width": 1366, "height": 768})
    first = lot.person("/f/demo-lot", viewport={"width": 390, "height": 844})
    second = lot.person("/f/demo-lot", viewport={"width": 320, "height": 640})
    lot.next(staff)
    seen.append(lot.check(sign, first, "available", 2, A03="available", B02="available"))

    # Two visitors hold at almost the same time. One keeps an old page open.
    second.goto("/f/demo-lot")
    stale = second.context.new_page()
    stale.errors = []
    stale.goto("/f/demo-lot")
    press(second, "Hold a space")
    expect(second.locator(".held .bay")).to_have_text("A03")
    first.goto("/f/demo-lot")
    first.get_by_label("How many minutes").fill("20")
    press(first, "Hold a space")
    expect(first.locator(".held .bay")).to_have_text("B02")
    expect(first.locator(".held")).to_contain_text("Held for you until 10:05")
    assert lot.saved() == [("A03", "held"), ("B02", "held")]
    watcher = lot.person("/f/demo-lot")
    seen.append(lot.check(sign, watcher, "Full", 0, A03="held", B02="held"))

    press(second, "Cancel")
    expect(second.locator("main")).to_contain_text("Hold cancelled")
    press(stale, "Hold a space")  # an old page cannot bring back an old offer
    expect(stale.get_by_role("alert")).to_contain_text("just taken")
    assert lot.saved() == [("A03", "cancelled"), ("B02", "held")]

    press(first, "I have parked in B02")
    expect(first.locator(".badge")).to_have_text("In use")
    expect(first.locator("main")).to_contain_text("10:20")
    press(first, "Extend")
    expect(first.locator("main")).to_contain_text("10:35")
    seen.append(lot.check(sign, watcher, "No spaces confirmed", 0, A03="waiting", B02="in_use"))

    # Plan ahead in one browser, arrive with the code in another.
    second.goto("/f/demo-lot/request")
    press(second, "Send request")
    expect(second.locator("main")).to_contain_text("not a reservation")
    code = second.locator("section .bay").first.inner_text()
    third = lot.person("/me")
    third.get_by_text("I have a code").click()
    third.get_by_label("Code from your request").fill(code)
    press(third, "Find my request")
    expect(third.locator("main")).to_contain_text("You can use this from 10:11")

    lot.next(staff)  # 10:05, a car in A03
    seen.append(lot.check(sign, watcher, "Full", 0, A03="occupied", B02="in_use"))
    first.goto("/me")
    first.get_by_text("Leave now").click()
    press(first, "Yes, I am leaving")
    expect(first.locator("main")).to_contain_text("Thank you")
    seen.append(lot.check(sign, watcher, "No spaces confirmed", 0, A03="occupied", B02="waiting"))

    lot.next(staff)  # 10:10
    seen.append(lot.check(sign, watcher, "Full", 0, A03="occupied", B02="occupied"))
    lot.next(staff)  # 10:15, the camera view moved
    expect(staff.locator("main")).to_contain_text("the camera view moved")
    seen.append(lot.check(sign, watcher, "Full", 0, A03="occupied", B02="occupied"))
    expect(sign.locator("footer")).to_contain_text("Latest update failed")
    third.goto("/me")
    press(third, "I have arrived")
    expect(third.get_by_role("alert")).to_contain_text("No space is confirmed")
    assert rows(lot.con, "SELECT status FROM advance_request") == [("pending",)]

    lot.next(staff)  # 10:20, recovered
    seen.append(lot.check(sign, watcher, "available", 2, A03="available", B02="available"))
    press(third, "I have arrived")
    expect(third.locator(".held .bay")).to_have_text("A03")
    seen.append(lot.check(sign, watcher, "available", 1, A03="held", B02="available"))
    assert rows(lot.con, "SELECT status FROM advance_request") == [("used",)]
    seen.append(lot.saved())
    return seen


def test_full_demonstration_twice_from_reset(lot):
    staff = lot.operator()
    one = journey(lot, staff)
    staff.goto("/operator")
    staff.get_by_text("Start again", exact=True).click()
    staff.get_by_label("To start again").fill("RESET")
    press(staff, "Reset replay")
    expect(staff.get_by_role("status").first).to_contain_text("Replay reset")
    assert lot.saved() == []
    assert journey(lot, staff) == one


def test_network_loss_and_sleep_withdraw_advice(lot):
    staff = lot.operator()
    lot.next(staff)
    sign, phone = lot.person("/f/demo-lot/sign", timed=True), lot.person("/f/demo-lot", timed=True)
    limit = lot.api(phone)["valid_for_seconds"]
    assert limit == 415
    for page in (sign, phone):
        page.context.set_offline(True)
        page.clock.run_for((limit - 3) * 1000)
    expect(sign.locator("#offline")).to_be_visible()
    expect(sign.locator(".count")).to_be_visible()  # still inside its limit
    expect(phone.get_by_text("2 spaces available")).to_be_visible()
    for page in (sign, phone):
        page.clock.run_for(5000)
        expect(page.locator(".when-expired").first).to_be_visible()
        for old in page.locator(".advice").all():
            expect(old).to_be_hidden()
    sign.context.set_offline(False)
    sign.clock.run_for(31_000)
    expect(sign.locator(".count")).to_be_visible()  # recovers by itself
    expect(sign.locator("#offline")).to_be_hidden()

    other = lot.person("/f/demo-lot", timed=True)
    other.context.set_offline(True)  # with a connection it would bring in the new page
    other.clock.fast_forward(3_600_000)  # the phone slept for an hour
    expect(other.locator(".when-expired").first).to_be_visible()
