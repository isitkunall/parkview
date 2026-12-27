"""Staff pages show exactly what was saved, and every action stays on its own page."""

import re

import pytest
from playwright.sync_api import expect

from parking.web import create_app

from .conftest import PASSPHRASE, START
from .helpers import MIN, add_layouts, rows, service, show
from .test_access import LOCAL
from .test_bookings import Phone
from .test_browser import edge  # noqa: F401 - shared fixture
from .test_pages import operator

WORDS = {"vacant": "Empty", "occupied": "Car", "uncertain": "Unsure"}


@pytest.fixture
def app(config, con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"], uncertain=["B05"])
    return create_app(config, lambda: START)


@pytest.fixture
def staff(app):
    client = app.test_client()
    client.form = {"token": operator(client)}
    return client


def test_outline_result_equals_saved_result(staff, con):
    con.execute("UPDATE batch SET capture_ms = capture_ms")  # nothing is worked out again
    saved = dict(rows(con, "SELECT bay_id, state FROM observation"))
    html = staff.get("/operator/vision", **LOCAL).text
    outlines = dict(
        (b, s) for s, b in re.findall(r'<g class="find f-(\w+)[^"]*" data-bay="(\w+)"', html)
    )
    assert outlines == saved and len(saved) == 10
    for bay, state in saved.items():
        row = re.search(rf'<tr data-bay="{bay}">.*?</tr>', html, re.S).group(0)
        assert f"{WORDS[state]}</span>" in row


def test_vision_names_the_changed_bays(staff, con):
    show(con, START + 1000, vacant=["A03", "B04"], uncertain=["B05"])
    html = staff.get("/operator/vision", **LOCAL).text
    assert "2 bays changed: B02, B04" in html
    first = rows(con, "SELECT min(id) FROM batch")[0][0]
    old = staff.get(f"/operator/vision?check={first}", **LOCAL).text
    assert "bays changed" not in old
    assert "not in the list" in staff.get("/operator/vision?check=999", **LOCAL).text
    assert staff.get("/operator/vision?check=x&site=y", **LOCAL).status_code == 200


def test_ending_a_stay_returns_to_bookings(app, staff, con):
    held = Phone(app).hold()
    page = staff.get("/operator/bookings", **LOCAL).text
    assert held["bay"] in page and "Held" in page
    path = f"/operator/stays/{held['allocation']}/end"
    if path not in page:
        path = re.search(r'action="([^"]*/end[^"]*)"', page).group(1)
    form = staff.form | {"reason": "wrong car", "from": "bookings"}
    reply = staff.post(path, data=form, **LOCAL)
    assert reply.status_code == 303 and "/operator/bookings" in reply.headers["Location"]
    assert rows(con, "SELECT status FROM allocation") == [("ended",)]


def test_every_staff_page_opens(staff):
    for page in ("", "/vision", "/bookings", "/check", "/phone"):
        reply = staff.get(f"/operator{page}", **LOCAL)
        assert reply.status_code == 200, page
        assert "Version" in reply.text
        for other in ("/operator/vision", "/operator/bookings", "/operator/check"):
            assert f'href="{other}"' in reply.text


def test_every_link_on_staff_pages_works(staff):
    seen, todo = set(), ["/operator"]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        reply = staff.get(path, **LOCAL)
        # The made-up photo of this test has a row but no file.
        made_up = path.startswith("/api/operator/media/1/preview")
        assert reply.status_code == (404 if made_up else 200), path
        if reply.mimetype == "text/html" and path.startswith("/operator"):
            todo += re.findall(r'(?:href|src)="(/[^"#]*)"', reply.text.replace("&amp;", "&"))
    assert {"/operator/vision", "/operator/bookings", "/operator/check"} <= seen


def test_pages_without_any_check(config, con):
    add_layouts(con)
    client = create_app(config, lambda: START + MIN).test_client()
    operator(client)
    assert "No checks yet" in client.get("/operator/vision", **LOCAL).text
    assert "No bookings yet" in client.get("/operator/bookings", **LOCAL).text


def test_close_a_bay_from_the_map(app, con, edge):  # noqa: F811
    with service(app) as base:
        context = edge.new_context(base_url=base, viewport={"width": 1366, "height": 768})
        page = context.new_page()
        page.goto("/operator/login")
        page.get_by_label("Passphrase").fill(PASSPHRASE)
        page.keyboard.press("Enter")
        page.locator('.site .map [data-bay="B02"]').first.click()
        page.get_by_role("button", name="Close B02").click()
        expect(page.get_by_role("status").first).to_contain_text("Bay updated")
        expect(page.locator('.map [data-bay="B02"]').first).to_have_attribute(
            "data-status", "closed"
        )
        context.close()
    b02 = app.test_client().get("/api/f/demo-lot/availability", **LOCAL).json["bays"][6]
    assert (b02["id"], b02["status"]) == ("B02", "closed")
