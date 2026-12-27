"""Version 3: the search strip, the two scanners, the suggested bay and check-in by staff."""

import io
import re

import cv2
import numpy as np
import pytest
import segno
from playwright.sync_api import expect

from parking import passes
from parking.clock import ReplayClock
from parking.web import create_app

from .conftest import START
from .helpers import MIN, add_layouts, rows, service, show
from .test_access import LOCAL
from .test_bookings import Phone
from .test_browser import edge  # noqa: F401 - shared fixture
from .test_check import SECRET, code_of, login
from .test_pages import operator, text


@pytest.fixture
def app(config, con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02", "B04"])
    return create_app(config, lambda: START)


@pytest.fixture
def client(app):
    return app.test_client()


# ---- search strip --------------------------------------------------------


@pytest.mark.parametrize(
    ("query", "place"),
    [
        ("", "/f/demo-lot"),
        ("site=demo-lot&date=2026-12-26&time=10:00&stay=120", "/f/demo-lot?stay=120"),
        ("site=demo-lot&date=2026-12-26&time=10:14&stay=30", "/f/demo-lot?stay=30"),
        ("site=demo-lot&date=2026-12-26&time=09:40&stay=30", "/f/demo-lot?stay=30"),
        (
            "site=demo-lot&date=2026-12-26&time=18:30&stay=60",
            "/f/demo-lot/request?stay=60&when=2026-12-26T18:30",
        ),
    ],
)
def test_search_opens_the_page_for_that_time(client, query, place):
    reply = client.get(f"/start?{query}", **LOCAL)
    assert (reply.status_code, reply.headers["Location"]) == (302, place)


@pytest.mark.parametrize(
    "day, hour, status",
    [("2026-12-26", "08:00", 400), ("2026-12-28", "10:00", 400), ("x", "", 422)],
)
def test_search_refuses_other_times_in_words(client, day, hour, status):
    words, _ = text(client, f"/start?site=demo-lot&date={day}&time={hour}", status)
    assert "time" in words.lower() and "Search availability" in words


def test_plan_page_takes_over_the_asked_time(client):
    _, html = text(client, "/f/demo-lot/request?stay=60&when=2026-12-26T18:30")
    assert re.search(r'name="window_start"[^>]*value="2026-12-26T18:30"', html)
    _, html = text(client, "/f/demo-lot/request?when=2031-01-01T00:00")
    assert re.search(r'name="window_start"[^>]*value="2026-12-26T10:', html)


# ---- entrance codes ------------------------------------------------------


@pytest.mark.parametrize(
    "code",
    ["demo-lot", " Demo Lot ", "http://localhost/f/demo-lot", "http://localhost/f/demo-lot/"],
)
def test_own_entrance_codes_open_the_car_park(client, code):
    reply = client.get("/api/scan", query_string={"code": code}, **LOCAL)
    assert reply.json == {"facility": "demo-lot", "name": "Test demo-lot", "open": "/f/demo-lot"}
    page = client.get("/scan", query_string={"code": code}, **LOCAL)
    assert page.headers["Location"] == "/f/demo-lot"


@pytest.mark.parametrize(
    ("code", "status"),
    [
        ("", 404),
        ("nowhere", 404),
        ("../operator", 404),
        ("http://evil.test/f/demo-lot", 422),
        ("http://localhost@evil.test/f/demo-lot", 422),
        ("http://localhost/pass/ABCD-EFGH", 422),
        ("http://localhost/operator", 404),
        ("http://[bad/f/demo-lot", 422),
        ("javascript:alert(1)", 404),
        ("x" * 5000, 404),
    ],
)
def test_other_codes_are_refused(client, code, status):
    assert client.get("/api/scan", query_string={"code": code}, **LOCAL).status_code == status
    if code:
        page = client.get("/scan", query_string={"code": code}, **LOCAL)
        assert page.status_code == status and 'id="problem"' in page.text


def qr(words):
    out = io.BytesIO()
    segno.make(words, error="m", micro=False).save(out, kind="png", scale=8, border=6)
    return out.getvalue()


@pytest.fixture
def scanner(app, edge):  # noqa: F811
    with service(app) as base:
        context = edge.new_context(base_url=base)
        page = context.new_page()
        page.asked = []
        page.on("request", lambda r: page.asked.append(r.url))
        page.goto("/scan")
        yield page, base
        context.close()


def choose(page, body):
    page.locator("[data-picture]").set_input_files(
        {"name": "sign.png", "mimeType": "image/png", "buffer": body}
    )


def test_picture_of_the_entrance_sign_opens_it(scanner):
    page, base = scanner
    choose(page, qr(f"{base}/f/demo-lot"))
    expect(page).to_have_url(f"{base}/f/demo-lot")


@pytest.mark.parametrize(
    ("words", "answer"),
    [
        ("https://example.com/menu", "not a Khaali entrance code"),
        ("ABCD-EFGH", "parking pass"),
        ("{base}/pass/ABCD-EFGH", "parking pass"),
        ("http://192.168.9.9:8000/f/demo-lot", "not a Khaali code"),
        ("{base}/f/nowhere", "No car park"),
    ],
)
def test_wrong_pictures_get_an_answer(scanner, words, answer):
    page, base = scanner
    choose(page, qr(words.format(base=base)))
    expect(page.locator("#problem")).to_contain_text(answer)
    assert page.url.endswith("/scan")
    assert not any("ABCD" in address for address in page.asked)  # a private code stays here


def test_picture_without_a_code_and_a_broken_file(scanner):
    page, _ = scanner
    choose(page, cv2.imencode(".png", np.full((200, 300), 200, np.uint8))[1].tobytes())
    expect(page.locator("#problem")).to_contain_text("No QR code was found")
    choose(page, b"not a picture")
    expect(page.locator("#problem")).to_contain_text("not a picture")


@pytest.mark.parametrize(
    ("name", "answer"), [("NotAllowedError", "blocked"), ("NotFoundError", "No camera was found")]
)
def test_refused_camera_is_explained(scanner, name, answer):
    page, _ = scanner
    page.evaluate(
        "n => { navigator.mediaDevices.getUserMedia ="
        " () => Promise.reject(new DOMException('no', n)); }",
        name,
    )
    page.get_by_role("button", name="Start camera").click()
    expect(page.locator("#problem")).to_contain_text(answer)


def test_phone_without_a_live_camera_gets_the_other_ways(app, edge):  # noqa: F811
    """Phones open the website over plain HTTP, where browsers offer no camera to a page."""
    with service(app) as base:
        context = edge.new_context(base_url=base, viewport={"width": 390, "height": 844})
        context.add_init_script(
            "Object.defineProperty(Navigator.prototype, 'mediaDevices', { value: undefined })"
        )
        page = context.new_page()
        page.goto("/scan")
        expect(page.locator("[data-no-camera]")).to_be_visible()
        expect(page.locator("[data-scan]")).to_be_hidden()
        page.get_by_label("Or type the car park code").fill("demo-lot")
        page.get_by_role("button", name="Open", exact=True).click()
        expect(page).to_have_url(f"{base}/f/demo-lot")
        context.close()


# ---- suggested bay -------------------------------------------------------


def test_nearest_bay_is_only_a_suggestion(client, con):
    _, html = text(client, "/f/demo-lot")
    near = re.findall(r'class="bay s-(\w+) can near" data-bay="(\w+)"', html)
    assert near == [("available", "B02")]
    assert rows(con, "SELECT count(*) FROM allocation") == [(0,)]
    show(con, START + 1)
    assert " near" not in "".join(re.findall(r'class="bay[^"]*"', text(client, "/f/demo-lot")[1]))


# ---- check-in by staff ---------------------------------------------------


@pytest.fixture
def desk(app, con):
    """A held bay, its code, and a staff member."""
    phone = Phone(app)
    held = phone.hold()
    staff = app.test_client()
    token = operator(staff)

    def confirm(code, path="/operator/check-in"):
        return staff.post(path, data={"token": token, "code": code}, **LOCAL)

    return phone, held, passes.show_code(code_of(con)), confirm


def test_staff_check_in_starts_the_stay_once(desk, con):
    phone, held, code, confirm = desk
    before = rows(con, "SELECT version FROM facility WHERE id = 'demo-lot'")[0][0]
    first = confirm(code)
    assert first.status_code == 200 and "Checked in" in first.text and held["bay"] in first.text
    assert rows(con, "SELECT status, checked_in_ms, departure_ms, version FROM allocation") == [
        ("active", START, START + 60 * MIN, 2)
    ]
    assert rows(con, "SELECT version FROM facility WHERE id = 'demo-lot'")[0][0] == before + 1
    assert confirm(code).status_code == 409  # used before
    assert rows(con, "SELECT version FROM allocation") == [(2,)]
    assert "In use" in phone.client.get("/me", **LOCAL).text


def test_staff_cannot_check_in_an_ended_hold(desk, con):
    phone, _, code, confirm = desk
    ReplayClock().advance(con, 6 * MIN)
    reply = confirm(code)
    assert reply.status_code == 410 and 'id="problem"' in reply.text
    assert rows(con, "SELECT checked_in_ms, departure_ms FROM allocation") == [(None, None)]
    assert "Your hold ended" in phone.client.get("/me", **LOCAL).text


def test_staff_cannot_check_in_a_cancelled_or_unknown_pass(desk, con):
    phone, held, code, confirm = desk
    phone.do(held, "cancel")
    assert confirm(code).status_code == 409
    for wrong in ("AAAA-AAAA", "", "junk"):
        assert confirm(wrong).status_code == 404
    assert rows(con, "SELECT status FROM allocation") == [("cancelled",)]


def test_a_visitor_cannot_confirm_a_check_in(desk, con):
    phone, _, code, _ = desk
    for path in ("/operator/check-in", "/api/operator/check-in"):
        reply = phone.client.post(
            path, data={"code": code}, headers={"X-CSRF-Token": phone.token}, **LOCAL
        )
        assert reply.status_code == 401
    assert rows(con, "SELECT status FROM allocation") == [("held",)]


def test_check_in_button_follows_the_result(app, con, edge):  # noqa: F811
    held = Phone(app).hold()
    code = passes.show_code(code_of(con))
    assert SECRET not in code
    with service(app) as base:
        context = edge.new_context(base_url=base)
        page = context.new_page()
        login(page)
        button = page.get_by_role("button", name="Confirm check-in")
        expect(button).to_be_hidden()
        page.get_by_label("Pass code").fill(code)
        page.get_by_role("button", name="Check code").click()
        button.click()
        expect(page.locator("[data-result] h2")).to_have_text("Checked in")
        expect(page.locator(".result-bay")).to_contain_text(held["bay"])
        expect(button).to_be_hidden()
        context.close()
