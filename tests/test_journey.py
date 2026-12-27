"""The driver's journey in Edge: choose on the map, hold, follow the route, change of plan."""

import re

import pytest
from playwright.sync_api import expect

from parking.clock import ReplayClock
from parking.web import create_app

from .conftest import START
from .helpers import MIN, add_layouts, rows, service, show
from .test_browser import edge  # noqa: F401 - shared fixture

PHONE = {"viewport": {"width": 390, "height": 844}, "has_touch": True}


@pytest.fixture
def visit(config, con, edge):  # noqa: F811
    """Opens pages as different visitors, on a car park with three empty bays."""
    add_layouts(con)
    show(con, START, vacant=["A03", "B02", "B04"])
    contexts, errors = [], []
    with service(create_app(config, lambda: START)) as base:

        def person(path="/f/demo-lot", **options):
            context = edge.new_context(base_url=base, **(options or PHONE))
            context.set_default_timeout(6000)
            contexts.append(context)
            page = context.new_page()
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.goto(path)
            return page

        yield person
        for context in contexts:
            context.close()
        assert errors == []


def press(page, name):
    page.get_by_role("button", name=name, exact=True).click()


def on_map(page, bay):
    return page.locator(f'.map [data-bay="{bay}"]')


def saved(con):
    return rows(con, "SELECT bay_id, status, stay_min FROM allocation ORDER BY rowid")


def test_book_from_map(visit, con):
    page = visit()
    expect(page.locator(".route-soft")).to_be_visible()
    on_map(page, "A03").tap()
    expect(page.locator(".route-soft")).to_be_hidden()  # it leads to Zone B
    on_map(page, "B04").tap()
    expect(page.get_by_role("radio", name="B04")).to_be_checked()
    expect(on_map(page, "B04")).to_have_class(re.compile("picked"))
    page.get_by_role("button", name="2 hours").click()
    expect(page.get_by_label("How many minutes")).to_have_value("120")
    expect(page.locator("[data-review]")).to_contain_text("B04 for 2 hours")
    page.locator("[data-hold]").click()
    expect(page.locator(".held .bay")).to_have_text("B04")
    assert saved(con) == [("B04", "held", 120)]


def test_quick_button_after_a_tap_on_the_map(visit, con):
    page = visit()
    expect(page.locator(".pick-bar")).to_be_hidden()
    on_map(page, "A03").tap()
    expect(page.locator(".pick-bar")).to_contain_text("A03 for 1 hour")
    page.locator("[data-pick-hold]").click()
    expect(page.locator(".held .bay")).to_have_text("A03")
    assert saved(con) == [("A03", "held", 60)]


def test_taken_bay_on_the_map_cannot_be_chosen(visit):
    page = visit()
    on_map(page, "A01").tap()
    expect(page.locator("[data-pick]")).to_have_text("A01: Occupied. Choose a green bay.")
    expect(page.get_by_role("radio", name="Choose for me")).to_be_checked()


def test_map_with_only_a_keyboard(visit):
    page = visit(viewport={"width": 1366, "height": 768})
    page.locator(".map .bay").first.focus()
    seen = set()
    for key in ("ArrowUp", "ArrowUp", "ArrowRight", "ArrowDown"):
        page.keyboard.press(key)
        seen.add(page.evaluate("document.activeElement.dataset.bay"))
    assert seen == {"A02", "A03", "B03", "B02"}
    page.keyboard.press("Enter")
    expect(page.get_by_role("radio", name="B02")).to_be_checked()


def test_map_zoom_and_reset(visit):
    page = visit(viewport={"width": 1366, "height": 768})
    size = lambda: float(page.locator(".map").first.get_attribute("viewBox").split()[2])  # noqa: E731
    whole = size()
    press(page, "Zoom in")
    page.wait_for_timeout(350)
    assert size() < whole * 0.7
    press(page, "Show the whole car park")
    page.wait_for_timeout(350)
    assert size() == whole


def test_book_without_scripts(visit, con):
    page = visit(java_script_enabled=False)
    expect(page.locator(".map-tools")).to_be_hidden()
    page.locator(".chip", has_text="B02").click()
    page.get_by_label("How many minutes").fill("45")
    press(page, "Hold a space")
    expect(page.locator(".held .bay")).to_have_text("B02")
    page.get_by_role("link", name="Show the route").click()
    expect(page.locator(".steps")).to_contain_text("B02")
    press(page, "I have parked in B02")
    press(page, "Extend")
    page.get_by_text("Leave now").click()
    press(page, "Yes, I am leaving")
    expect(page.locator("main")).to_contain_text("Thank you")
    assert saved(con) == [("B02", "released", 60)]


def test_choice_survives_refresh(visit):
    page = visit()
    on_map(page, "B02").tap()
    page.get_by_role("button", name="30 min").click()
    page.reload()
    expect(page.get_by_role("radio", name="B02")).to_be_checked()
    expect(page.get_by_label("How many minutes")).to_have_value("30")


def test_taken_bay_keeps_the_time(visit, con):
    first, second = visit(), visit()
    for page in (first, second):
        on_map(page, "B02").tap()
        page.get_by_role("button", name="2 hours").click()
    first.locator("[data-hold]").click()
    expect(first.locator(".held .bay")).to_have_text("B02")
    second.locator("[data-hold]").click()
    expect(second.locator("#problem")).to_be_focused()
    expect(second.locator("#problem")).to_contain_text("B02")
    expect(second.get_by_label("How many minutes")).to_have_value("120")
    assert saved(con) == [("B02", "held", 120)]  # nothing was given instead


def test_new_image_comes_in_by_itself(visit, con):
    page = visit("/me")
    page.clock.install()
    page.goto("/f/demo-lot")
    on_map(page, "B04").click()
    ReplayClock().advance(con, 5 * MIN)
    show(con, START + 5 * MIN, vacant=["B04"])
    page.clock.run_for(32_000)
    expect(page.locator(".count")).to_contain_text("1 space available")
    expect(page.get_by_role("radio", name="B04")).to_be_checked()  # the choice is kept
    ReplayClock().advance(con, 5 * MIN)
    show(con, START + 10 * MIN, vacant=["A03"])
    page.clock.run_for(32_000)
    expect(page.locator("[data-pick]")).to_contain_text("B04 is not free any more")
    expect(page.get_by_role("radio", name="Choose for me")).to_be_checked()


def test_old_image_disables_choice(visit, con):
    ReplayClock().advance(con, 60 * MIN)
    page = visit()
    expect(page.locator("main")).to_contain_text("Availability unknown")
    assert page.locator(".map .bay.can, [data-hold], [name=bay]").count() == 0


# ---- route page ----------------------------------------------------------


def hold(page, bay):
    on_map(page, bay).tap()
    page.locator("[data-hold]").click()
    page.get_by_role("link", name="Show the route").click()
    expect(page.get_by_role("heading", level=1)).to_contain_text(bay)


def test_route_page_shows_the_way_to_the_held_bay(visit):
    page = visit()
    hold(page, "B02")
    expect(page.locator(".steps")).to_contain_text("turn right into Zone B")
    expect(page.locator(".map .own")).to_have_attribute("data-bay", "B02")
    end = page.evaluate(
        "() => { const p = document.querySelector('.route-line'), q = p.getPointAtLength(1e6),"
        " m = p.getScreenCTM(), b = document.querySelector('.own .floor').getBoundingClientRect();"
        " const x = q.x * m.a + m.e, y = q.y * m.d + m.f;"
        " return Math.max(b.left - x, x - b.right, b.top - y, y - b.bottom); }"
    )
    assert end < 6  # the line ends at the bay on the screen
    expect(page.locator("main")).to_contain_text("It does not follow your car")
    press(page, "Show again")
    expect(page.locator(".route")).to_have_class(re.compile("drawing"))


def test_taken_bay_gives_new_route_from_here(visit, con):
    page = visit()
    hold(page, "B02")
    press(page, "This bay is taken")
    expect(page.get_by_role("heading", level=1)).to_have_text("From B02 to B04")
    assert saved(con) == [("B02", "moved", 60), ("B04", "held", 60)]


def test_route_readable_offline_after_loading(visit):
    page = visit()
    hold(page, "A03")
    page.context.set_offline(True)
    expect(page.locator("#offline")).to_be_visible()
    expect(page.locator(".route-line")).to_be_visible()
    expect(page.locator(".steps")).to_contain_text("A03")


def test_reduced_motion_shows_full_line(visit):
    page = visit(viewport={"width": 390, "height": 844}, reduced_motion="reduce", has_touch=True)
    hold(page, "A03")
    page.wait_for_timeout(200)
    assert page.locator(".route-line").evaluate("e => e.style.strokeDasharray") == ""


def test_route_without_a_booking_goes_to_my_booking(visit):
    page = visit("/me/route")
    assert page.url.endswith("/me")
