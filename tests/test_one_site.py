"""One website: every page is reached by links from the homepage, and leads back to it."""

import re
from dataclasses import replace

import pytest

from parking.web import create_app

from .conftest import START
from .helpers import add_layouts, service, show
from .test_access import LOCAL
from .test_bookings import Phone
from .test_browser import edge  # noqa: F401 - shared fixture
from .test_pages import operator

LINK = "http://192.168.1.20:8000"
AWAY = {"base_url": LINK, "environ_overrides": {"REMOTE_ADDR": "192.168.1.50"}}
SIGN = "/f/b7-lot/sign"
PAGES = {
    "/", "/find", "/how-it-works", "/scan", "/me", "/technology", "/help", "/about",
    "/f/b7-lot", "/f/b7-lot/request", SIGN,
}  # fmt: skip


@pytest.fixture
def app(config, con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    hosts = (*config.allowed_hosts, "192.168.1.20")
    linked = replace(config, allowed_hosts=hosts, public_base_url=LINK)
    return create_app(linked, lambda: START)


def links(html):
    return set(re.findall(r'<a [^>]*href="(/[^"#?]*)', html))


def walk(client, where):
    """Follows links only, like a visitor who knows one address."""
    pages, todo = {}, ["/"]
    while todo:
        path = todo.pop()
        if path in pages:
            continue
        reply = client.get(path, follow_redirects=True, **where)
        assert reply.status_code == 200, path
        pages[path] = links(reply.text)
        todo += pages[path]
    return pages


def test_everything_is_reached_from_the_homepage_on_a_phone(app):
    pages = walk(app.test_client(), AWAY)
    assert set(pages) >= PAGES
    assert not [p for p in pages if p.startswith("/operator")]  # it would only be refused
    for path, found in pages.items():
        assert "/" in found, f"{path} has no way back to the homepage"


def test_laptop_also_offers_the_operator_login(app):
    pages = walk(app.test_client(), LOCAL)
    assert set(pages) >= PAGES | {"/operator/login"}
    for path in PAGES - {SIGN}:
        assert "/operator/login" in pages[path], path


@pytest.mark.parametrize("host, who", [(LINK, "127.0.0.1"), ("http://localhost", "192.168.1.50")])
def test_operator_link_needs_both_laptop_checks(app, host, who):
    reply = app.test_client().get("/", base_url=host, environ_overrides={"REMOTE_ADDR": who})
    assert reply.status_code == 200 and "/operator" not in reply.text


def test_homepage_itself_names_the_main_features(app):
    found = links(app.test_client().get("/", **AWAY).text)
    assert found >= PAGES - {"/"}


def test_route_is_reached_after_a_hold(app):
    phone = Phone(app)
    phone.hold()
    assert "/me/route" in links(phone.client.get("/me", **LOCAL).text)
    assert {"/me", "/"} <= links(phone.client.get("/me/route", **LOCAL).text)


def test_staff_pages_lead_back_to_the_website(app):
    client = app.test_client()
    operator(client)
    for page in ("", "/vision", "/bookings", "/check", "/phone"):
        html = client.get(f"/operator{page}", **LOCAL).text
        assert re.search(r'href="/"[^>]*>Main website</a>', html), page


def test_sign_hides_its_way_back_in_full_screen(app, edge):  # noqa: F811
    with service(app) as base:
        context = edge.new_context(base_url=base, viewport={"width": 1366, "height": 768})
        page = context.new_page()
        page.goto(SIGN)
        back = page.get_by_role("link", name="Main website")
        assert back.is_visible()
        page.get_by_role("button", name="Full screen").click()
        page.wait_for_function("document.fullscreenElement")
        assert not back.is_visible()  # drivers at the gate see only the sign
        page.evaluate("document.exitFullscreen()")
        page.wait_for_function("!document.fullscreenElement")
        back.click()
        page.wait_for_url(f"{base}/")
        context.close()
