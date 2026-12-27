import logging
import re

import pytest

from parking import security as sec
from parking.web import create_app

from .conftest import PASSPHRASE, START, add_hold

LOCAL = {"base_url": "http://localhost"}
FIRST, SECOND = "first".ljust(43, "x"), "second".ljust(43, "x")
BLOCK = "/api/operator/f/demo-lot/bays/A03/block"


class Time:
    ms = START

    def __call__(self):
        return self.ms


@pytest.fixture
def moment():
    return Time()


@pytest.fixture
def app(config, con, moment):
    return create_app(config, moment)


def page_token(client, path="/operator/login"):
    return re.search(r'name="token" value="(\w+)"', client.get(path, **LOCAL).text).group(1)


def login(client, phrase=PASSPHRASE):
    return client.post(
        "/api/operator/login",
        json={"passphrase": phrase},
        headers={"X-CSRF-Token": page_token(client)},
        **LOCAL,
    )


def operator(app):
    client = app.test_client()
    reply = login(client)
    assert reply.status_code == 200
    return client, {"X-CSRF-Token": reply.json["csrf_token"]}


def blocked(con):
    return con.execute(
        "SELECT is_blocked, recheck_after_ms FROM bay_state WHERE bay_id = 'A03'"
    ).fetchone()


def test_public_cannot_change_a_bay(app, con):
    client = app.test_client()
    assert client.post(BLOCK, **LOCAL).status_code == 401
    token = page_token(client)
    assert client.post(BLOCK, headers={"X-CSRF-Token": token}, **LOCAL).status_code == 401
    client.set_cookie("op", "guess")
    assert client.post(BLOCK, headers={"X-CSRF-Token": token}, **LOCAL).status_code == 401
    assert blocked(con)["is_blocked"] == 0
    assert client.get("/operator", **LOCAL).status_code == 302


def test_operator_closes_and_reopens_a_bay(app, con):
    client, headers = operator(app)
    assert client.post(BLOCK, headers=headers, **LOCAL).json["changed"] is True
    assert client.post(BLOCK, headers=headers, **LOCAL).json["changed"] is False
    assert tuple(blocked(con)) == (1, None)
    client.post(BLOCK.replace("/block", "/unblock"), headers=headers, **LOCAL)
    assert tuple(blocked(con)) == (0, START)  # needs a newer image before it is offered
    actions = [r["action"] for r in con.execute("SELECT action FROM audit ORDER BY id")]
    assert actions == ["login", "block", "unblock"]


def test_forged_change_is_refused(app, con):
    client, _ = operator(app)
    other, _ = operator(app)
    stranger = page_token(app.test_client())
    for headers in ({}, {"X-CSRF-Token": "x"}, {"X-CSRF-Token": "é"}, {"X-CSRF-Token": stranger}):
        reply = client.post(BLOCK, headers=headers, **LOCAL)
        assert (reply.status_code, reply.json["error"]["code"]) == (403, "bad_token")
    assert blocked(con)["is_blocked"] == 0


def test_bay_of_another_site_is_not_found(app, con):
    client, headers = operator(app)
    for path in ("sample-two/bays/A03", "nowhere/bays/A03", "demo-lot/bays/C01"):
        reply = client.post(f"/api/operator/f/{path}/block", headers=headers, **LOCAL)
        assert reply.status_code == 404
    assert blocked(con)["is_blocked"] == 0


def test_session_ends_when_idle_or_logged_out(app, moment):
    client, headers = operator(app)
    moment.ms += sec.OPERATOR_IDLE_MS - 1
    assert client.post(BLOCK, headers=headers, **LOCAL).status_code == 200
    moment.ms += sec.OPERATOR_IDLE_MS
    assert client.post(BLOCK, headers=headers, **LOCAL).status_code == 401
    client, headers = operator(app)
    old = client.get_cookie("op").value
    assert client.post("/api/operator/logout", headers=headers, **LOCAL).status_code == 200
    client.set_cookie("op", old)
    assert client.post(BLOCK, headers=headers, **LOCAL).status_code == 401


def test_login_limit(app, moment):
    client = app.test_client()
    assert [login(client, "wrong").status_code for _ in range(6)] == [401] * 5 + [429]
    limited = login(client)
    assert limited.status_code == 429
    assert int(limited.headers["Retry-After"]) == 901
    moment.ms += 15 * 60_000
    assert login(client).status_code == 200


def test_login_needs_a_form_token(app):
    reply = app.test_client().post("/api/operator/login", json={"passphrase": PASSPHRASE}, **LOCAL)
    assert reply.status_code == 403


def test_login_page_works_without_scripts(app):
    client = app.test_client()
    form = {"token": page_token(client), "passphrase": "wrong"}
    refused = client.post("/operator/login", data=form, **LOCAL)
    assert refused.status_code == 401
    assert 'role="alert"' in refused.text
    form["passphrase"] = PASSPHRASE
    assert client.post("/operator/login", data=form, **LOCAL).status_code == 303
    assert "Close A03" in client.get("/operator", **LOCAL).text
    form = {"token": page_token(client, "/operator")}
    client.post("/operator/f/demo-lot/bays/A03/block", data=form, **LOCAL)
    assert "Reopen A03" in client.get("/operator", **LOCAL).text
    assert client.post("/operator/logout", data=form, **LOCAL).status_code == 303
    assert client.get("/operator", **LOCAL).status_code == 302


@pytest.mark.parametrize("body", [{}, {"passphrase": 1}, {"passphrase": "x", "more": 1}, [], "x"])
def test_bad_login_body(app, body):
    client = app.test_client()
    headers = {"X-CSRF-Token": page_token(client)}
    reply = client.post("/api/operator/login", json=body, headers=headers, **LOCAL)
    assert reply.status_code == 400


def test_cookie_flags_and_stored_hashes(app, con):
    client = app.test_client()
    page = client.get("/operator/login", **LOCAL)
    for flag in ("HttpOnly", "SameSite=Lax"):
        assert flag in page.headers["Set-Cookie"]
    assert con.execute("SELECT count(*) FROM visitor").fetchone()[0] == 0  # viewing stores nothing
    client, _ = operator(app)
    token = client.get_cookie("op").value
    stored = con.execute("SELECT token_hash FROM operator_session").fetchone()[0]
    assert stored == sec.digest(token) != token


def test_visitor_sees_only_own_booking(app, con):
    for number, token in ((1, FIRST), (2, SECOND)):
        con.execute("INSERT INTO visitor VALUES (?, ?, 0)", (number, sec.digest(token)))
    add_hold(con, "one", "A03", 1)
    first, second, nobody = (app.test_client() for _ in range(3))
    first.set_cookie("pv", FIRST)
    second.set_cookie("pv", SECOND)
    assert first.get("/api/me", **LOCAL).json["allocations"][0]["bay"] == "A03"
    assert second.get("/api/me", **LOCAL).json["allocations"] == []
    assert nobody.get("/api/me", **LOCAL).json["allocations"] == []
    assert sec.owned_allocation(con, "one", FIRST)["id"] == "one"
    assert sec.owned_allocation(con, "one", SECOND) is None
    assert sec.owned_allocation(con, "one", None) is None


def test_hold_shows_as_expired_at_its_exact_end(app, con):
    from parking.clock import ReplayClock

    con.execute("INSERT INTO visitor VALUES (1, ?, 0)", (sec.digest(FIRST),))
    add_hold(con, "one", "A03", 1)
    client = app.test_client()
    client.set_cookie("pv", FIRST)
    seen = []
    for step in (299_999, 1):
        ReplayClock().advance(con, step)
        seen.append(client.get("/api/me", **LOCAL).json["allocations"][0]["status"])
    assert seen == ["held", "expired"]


def test_changed_host_is_refused(app):
    client = app.test_client()
    assert client.get("/healthz", base_url="http://evil.example").status_code == 400
    assert client.get("/healthz", base_url="http://localhost:8000").status_code == 200


def test_large_body_is_refused(app):
    client = app.test_client()
    headers = {"X-CSRF-Token": page_token(client)}
    reply = client.post(
        "/api/operator/login", json={"passphrase": "x" * 70_000}, headers=headers, **LOCAL
    )
    assert reply.status_code == 413


def test_logs_hold_no_secrets(app, caplog):
    caplog.set_level(logging.INFO, "parking")
    client, headers = operator(app)
    client.post(BLOCK + "?code=PRIVATE1", headers=headers, **LOCAL)
    client.get("/private-path-PRIVATE2", **LOCAL)
    login(app.test_client(), "wrong PRIVATE3")
    assert "/api/operator/login" in caplog.text
    for secret in (
        PASSPHRASE,
        "PRIVATE",
        client.get_cookie("op").value,
        client.get_cookie("pv").value,
        headers["X-CSRF-Token"],
    ):
        assert secret not in caplog.text


def test_public_health_has_no_private_fields(app):
    client = app.test_client()
    assert set(client.get("/healthz", **LOCAL).json) == {"status"}
    assert set(client.get("/readyz", **LOCAL).json) == {"status", "mode", "checks"}


KEYS = {"cam-01": "d" * 40}


def signed(seq="7", at="2026-12-26T04:30:00Z", body=b"image", key=KEYS["cam-01"], name="cam-01"):
    return (name, seq, at, sec.device_signature(key, name, seq, at, body), body)


def test_device_signature_accepts_a_genuine_image():
    assert sec.check_device(KEYS, *signed(), START) == (7, START)


@pytest.mark.parametrize(
    ("message", "now", "code"),
    [
        (signed(key="x" * 40), START, "bad_signature"),
        (signed(name="cam-99"), START, "bad_signature"),
        (signed(name="cam-99", key="unknown"), START, "bad_signature"),
        ((*signed()[:4], b"changed"), START, "bad_signature"),
        (("cam-01", "8", *signed()[2:]), START, "bad_signature"),
        (signed(seq="-1"), START, "invalid_input"),
        (signed(seq="²"), START, "invalid_input"),
        (signed(at="yesterday"), START, "bad_time"),
        (signed(at="2026-12-26T04:30:00"), START, "bad_time"),
        (signed(), START - 5_001, "bad_time"),
        (signed(), START + 600_001, "bad_time"),
    ],
)
def test_device_refusals(message, now, code):
    with pytest.raises(sec.DeviceError) as error:
        sec.check_device(KEYS, *message, now)
    assert error.value.code == code


def test_device_time_limits_are_inclusive():
    for now in (START - 5_000, START + 600_000):
        assert sec.check_device(KEYS, *signed(), now)


def test_request_codes():
    codes = {sec.new_code() for _ in range(500)}
    assert len(codes) == 500
    assert all(len(c) == 10 and set(c) <= set(sec.CODE_LETTERS) for c in codes)
    assert len(sec.CODE_LETTERS) == 32
