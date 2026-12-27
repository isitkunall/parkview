"""Every address against every role, so a new address cannot be forgotten."""

import re

import pytest

from parking.web import create_app

from .conftest import START
from .helpers import add_layouts, show
from .test_access import LOCAL
from .test_bookings import Phone
from .test_pages import operator

PUBLIC = {
    "/", "/start", "/find", "/how-it-works", "/technology", "/impact", "/scan", "/api/scan",
    "/help", "/about",
    "/healthz", "/readyz", "/favicon.ico",
    "/me", "/me/route", "/pass/<code>", "/operator/login",
    "/api/facilities", "/api/me", "/api/device/time",
    "/api/f/<name>/availability", "/api/f/<name>/route",
    "/f/<name>", "/f/<name>/sign", "/f/<name>/qr.<any(png, svg):kind>", "/f/<name>/request",
    "/static/<path:filename>",
}  # fmt: skip
VALUES = {"name": "demo-lot", "bay": "A03", "number": 1, "action": "cancel"}
VALUES |= {"filename": "css/parts.css", "kind": "svg", "code": "ABCD-EFGH"}


@pytest.fixture
def app(config, con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    return create_app(config, lambda: START)


def calls(app):
    for rule in app.url_map.iter_rules():
        path = rule.rule
        for name in rule.arguments:
            for kind in ("", "int:", "path:"):
                path = path.replace(f"<{kind}{name}>", str(VALUES[name]))
        path = re.sub(r"<any\((\w+)[^>]*>", r"\1", path)  # the first allowed word
        assert "<" not in path, path
        for method in rule.methods - {"HEAD", "OPTIONS"}:
            yield rule.rule, method, path


def test_public_reads_are_only_the_listed_ones(app):
    client = app.test_client()
    for rule, method, path in calls(app):
        if method == "GET" and rule not in PUBLIC:
            reply = client.get(path, **LOCAL)
            to_login = reply.headers.get("Location") == "/operator/login"
            assert reply.status_code == 401 or (reply.status_code == 302 and to_login), rule


def test_no_change_without_a_form_token(app, con):
    client = app.test_client()
    client.get("/me", **LOCAL)  # has a cookie, but sends no token
    before = "\n".join(con.iterdump())
    for rule, method, path in calls(app):
        if method != "GET":
            status = client.open(path, method=method, json={}, **LOCAL).status_code
            assert status in (400, 401, 403), (rule, status)
    assert "\n".join(con.iterdump()) == before


def test_visitor_cannot_use_operator_addresses(app, con):
    phone = Phone(app)
    for rule, method, path in calls(app):
        if "operator" in rule and "login" not in rule and method != "GET":
            headers = {"X-CSRF-Token": phone.token, "Idempotency-Key": "k" * 16}
            reply = phone.client.open(path, method=method, json={}, headers=headers, **LOCAL)
            assert reply.status_code == 401, rule


def test_operator_token_does_not_work_for_another_session(app):
    staff, other = app.test_client(), app.test_client()
    token = operator(staff)
    operator(other)
    reply = other.post(
        "/api/operator/f/demo-lot/bays/A03/block",
        json={},
        headers={"X-CSRF-Token": token},
        **LOCAL,
    )
    assert reply.status_code in (403, 404)


@pytest.mark.parametrize(
    "path",
    [
        "/static/../config.toml",
        "/static/..%2f..%2fconfig.toml",
        "/media/n1",
        "/data/test/parking.db",
    ]
    + ["/static/%2e%2e/web.py", "/static/..\\web.py", "/api/operator/media/1/preview"],
)
def test_private_files_cannot_be_reached(app, path):
    assert app.test_client().get(path, **LOCAL).status_code in (400, 401, 404)


def test_cookie_lasts_a_day_and_is_renewed(app):
    client = app.test_client()
    first = client.get("/me", **LOCAL).headers["Set-Cookie"]
    again = client.get("/me", **LOCAL).headers["Set-Cookie"]
    assert first.split(";")[0] == again.split(";")[0]
    assert "Max-Age=86400" in again and "HttpOnly" in again and "SameSite=Lax" in again


def test_unknown_visitor_cookie_values_are_ignored(app):
    client = app.test_client()
    client.set_cookie("pv", "<script>" * 20)
    reply = client.get("/me", **LOCAL)
    assert reply.status_code == 200 and "<script>" not in reply.text
