import io
import re
from dataclasses import replace

import cv2
import numpy as np
import pytest

from parking import network, replay
from parking.clock import ReplayClock
from parking.db import set_meta
from parking.web import create_app
from parking.worker import REQUEST

from .conftest import START
from .helpers import BAYS, MIN, add_layouts, rows, show
from .test_access import LOCAL, login, page_token

PHONE_URL = "http://192.168.1.20:8000"


@pytest.fixture
def site(con):
    add_layouts(con)
    con.execute("INSERT INTO lease VALUES ('worker', 'w', ?)", (START + 60 * MIN,))
    return con


@pytest.fixture
def client(config, site):
    return create_app(config, lambda: START).test_client()


def text(client, path, status=200):
    reply = client.get(path, **LOCAL)
    assert reply.status_code == status
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", reply.text)), reply.text


def operator(client):
    assert login(client).status_code == 200
    return page_token(client, "/operator")


def picture(shade=80, size=(1280, 720)):
    return cv2.imencode(".jpg", np.full((size[1], size[0], 3), shade, np.uint8))[1].tobytes()


def post(client, path, token, **data):
    return client.post(path, data={"token": token, **data}, **LOCAL)


def upload(client, token, body, kind="still", at="2026-12-26T10:00:00"):
    return post(
        client,
        "/operator/f/demo-lot/media",
        token,
        file=(io.BytesIO(body), "x.jpg"),
        kind=kind,
        captured_at=at,
    )


# ---- shell and health ----------------------------------------------------


def test_home_shows_real_health(client, site):
    show(site, START, vacant=["A03"])
    words, html = text(client, "/")
    assert "1 space available" in words
    assert "Availability unknown" in words  # the other site
    assert "Image checks Running" in words
    assert "http" not in re.sub(r"http://www.w3.org", "", html)  # nothing from the internet
    site.execute("DELETE FROM lease")
    assert "Image checks Stopped" in text(client, "/")[0]


def test_broken_database_gives_a_readable_page(config, tmp_path):
    client = create_app(replace(config, data_dir=tmp_path / "gone")).test_client()
    words, html = text(client, "/", 503)
    assert "not ready" in words
    assert "Try again" in words
    assert "Traceback" not in html


def test_every_link_on_public_pages_works(client, site):
    show(site, START, vacant=["A03"])
    seen, todo = set(), ["/"]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        reply = client.get(path, **LOCAL)
        if path == "/start":  # Book Now
            assert (reply.status_code, reply.headers["Location"]) == (302, "/f/demo-lot")
            continue
        assert reply.status_code == 200, path
        if reply.mimetype == "text/html":
            todo += [p for p in re.findall(r'(?:href|src)="(/[^"#]*)"', reply.text)]
    assert {"/f/demo-lot", "/f/sample-two", "/static/js/fresh.js", "/technology", "/scan"} <= seen


# ---- sign and phone ------------------------------------------------------


def test_sign_and_phone_agree(client, site):
    show(site, START, vacant=["A03", "B02", "B04"])
    ReplayClock().advance(site, 2 * MIN)
    sign, sign_html = text(client, "/f/demo-lot/sign")
    phone, phone_html = text(client, "/f/demo-lot")
    assert "3 spaces available" in sign and "3 spaces available" in phone
    assert "Zone A 1" in sign and "Zone B 2" in sign
    assert re.findall(r'aria-label="(Turn \w+)"', sign_html) == ["Turn left", "Turn right"]
    assert "Image taken 10:00 , 2 min ago" in sign and "Image taken 10:00 , 2 min ago" in phone
    assert 'data-valid-for="300"' in sign_html and 'data-valid-for="300"' in phone_html
    assert "Zone B has spaces" in phone and "first empty bay" in phone
    assert " chosen" not in phone  # D-013: no single bay is pointed out without a hold
    assert "turn right into Zone B" in phone
    assert "not a reservation" in phone


@pytest.mark.parametrize(
    ("vacant", "uncertain", "minutes", "expected"),
    [
        ([], [], 1, "Full"),
        ([], ["A01"], 1, "No spaces confirmed"),
        (BAYS, [], 7, "Availability unknown"),
        (None, [], 0, "No image yet"),
    ],
)
def test_no_offer_is_shown_without_evidence(client, site, vacant, uncertain, minutes, expected):
    if vacant is not None:
        show(site, START, vacant=vacant, uncertain=uncertain)
    if minutes:
        ReplayClock().advance(site, minutes * MIN)
    for path in ("/f/demo-lot", "/f/demo-lot/sign"):
        words, html = text(client, path)
        assert expected in words
        for wrong in ("available", "has spaces", "Turn left"):
            assert wrong not in words
        assert 'class="path"' not in html


def test_closed_site_and_failed_update(client, site):
    from parking.batch import record_failure

    show(site, START, vacant=["A03"])
    record_failure(site, "demo-lot", START + 5 * MIN, "no_image")
    for path in ("/f/demo-lot", "/f/demo-lot/sign"):
        assert "Latest update failed" in text(client, path)[0]
    site.execute("UPDATE facility SET is_open = 0")
    for path in ("/f/demo-lot", "/f/demo-lot/sign"):
        words, _ = text(client, path)
        assert "Closed" in words and "has spaces" not in words and "1 space" not in words


def test_unknown_site_opens_no_other(client):
    for path in ("/f/nowhere", "/f/nowhere/sign", "/f/nowhere/qr.png"):
        words, _ = text(client, path, 404)
        assert "could not find" in words and "Demo" not in words


# ---- QR ------------------------------------------------------------------


def test_qr_opens_the_same_site_as_the_sign(config, site, monkeypatch):
    monkeypatch.setattr(network, "wifi_addresses", lambda: ["192.168.1.20"])
    monkeypatch.setattr(network, "answers", lambda host, port: True)
    client = create_app(
        replace(config, public_base_url=PHONE_URL, allowed_hosts=("localhost", "192.168.1.20")),
        lambda: START,
    ).test_client()
    for name in ("demo-lot", "sample-two"):
        reply = client.get(f"/f/{name}/qr.png", headers={"X-Forwarded-Host": "evil.test"}, **LOCAL)
        image = cv2.imdecode(np.frombuffer(reply.data, np.uint8), cv2.IMREAD_COLOR)
        found = cv2.QRCodeDetector().detectAndDecode(image)[0]
        assert found == f"{PHONE_URL}/f/{name}"
        words, _ = text(client, f"/f/{name}/sign")
        assert found.removeprefix("http://") in words and "safely stopped" in words
        second = client.application.test_client()
        assert second.get(f"/f/{name}", base_url=PHONE_URL).status_code == 200
    assert client.get("/f/demo-lot/sign", base_url="http://evil.test").status_code == 400


@pytest.mark.parametrize(
    "url", ["", "http://localhost:8000", "http://127.0.0.1:8000", "http://0.0.0.0", "http://[::1]"]
)
def test_no_qr_for_an_address_phones_cannot_open(config, site, url):
    client = create_app(replace(config, public_base_url=url), lambda: START).test_client()
    assert client.get("/f/demo-lot/qr.png", **LOCAL).status_code == 404
    words, html = text(client, "/f/demo-lot/sign")
    assert "/qr." not in html and "Phone link" in words


# ---- operator ------------------------------------------------------------


def test_public_cannot_use_operator_actions(client, site):
    token = page_token(client)
    for path in ("f/demo-lot/media", "f/demo-lot/batches", "replay/next", "replay/reset"):
        for start in ("/operator/", "/api/operator/"):
            assert post(client, start + path, token).status_code == 401
    assert client.get("/api/operator/f/demo-lot/media", **LOCAL).status_code == 401
    assert client.get("/api/operator/media/1/preview", **LOCAL).status_code == 401


def test_add_check_and_delete_a_photo(client, site, config):
    token = operator(client)
    assert upload(client, token, picture()).status_code == 303
    assert rows(site, "SELECT source, original_capture_ms FROM media") == [("operator", START)]
    assert rows(site, "SELECT count(*) FROM batch") == [(0,)]  # adding is not checking
    shown = client.get("/api/operator/media/1/preview", **LOCAL)
    assert shown.mimetype == "image/jpeg" and len(shown.data) < 50_000
    first = post(client, "/operator/f/demo-lot/batches", token, media="1")
    assert first.status_code == 303
    again = post(client, "/operator/f/demo-lot/batches", token, media="1")
    assert again.status_code == 409 and "Please wait" in again.text
    assert "checking an image" in text(client, "/operator")[0]
    assert post(client, "/operator/media/1/delete", token).status_code == 409
    site.execute("DELETE FROM meta WHERE key = ?", (REQUEST,))
    assert post(client, "/operator/media/1/delete", token).status_code == 303
    assert not list((config.mode_dir / "media").iterdir())
    assert post(client, "/operator/media/1/delete", token).status_code == 404


def test_bad_files_and_times(client, site):
    token = operator(client)
    for reply, status, words in (
        (upload(client, token, b"junk"), 415, "JPEG"),
        (upload(client, token, picture(size=(640, 480))), 422, "wrong picture size"),
        (upload(client, token, picture(), at="2026-12-26T10:00:06"), 422, "future"),
        (upload(client, token, picture(), at="soon"), 422, "date and time"),
        (upload(client, token, picture(), kind="film"), 400, "photo or clip"),
        (post(client, "/operator/f/demo-lot/media", token), 400, "Choose a file"),
        (upload(client, token, b"\xff\xd8\xff" + b"0" * 11 * 1024 * 1024), 413, "too large"),
    ):
        assert reply.status_code == status
        assert words in reply.text and 'id="problem"' in reply.text
    assert rows(site, "SELECT count(*) FROM media") == [(0,)]
    upload(client, token, picture())
    assert upload(client, token, picture(), at="2026-12-26T09:59:00").status_code == 409


def test_nothing_waits_for_a_stopped_worker(client, site):
    token = operator(client)
    upload(client, token, picture())
    site.execute("DELETE FROM lease")
    assert post(client, "/operator/f/demo-lot/batches", token, media="1").status_code == 503
    assert post(client, "/operator/replay/next", token).status_code == 503
    assert "python -m parking worker" in text(client, "/operator")[0]
    assert rows(site, "SELECT count(*) FROM meta WHERE key = ?", REQUEST) == [(0,)]


def test_replay_buttons(client, site):
    import json

    token = operator(client)
    assert post(client, "/operator/replay/next", token).status_code == 409  # nothing loaded
    steps = [{"media": None, "capture_ms": START + n * 5 * MIN} for n in range(2)]
    set_meta(site, "scenario", json.dumps({"facility": "demo-lot", "steps": steps}))
    assert post(client, "/operator/replay/next", token).status_code == 303
    assert "no image arrived" in text(client, "/operator")[0]
    for word in ("", "reset", "RESET "):
        assert post(client, "/operator/replay/reset", token, confirm=word).status_code == 400
    assert replay.progress(site) == (1, 2)
    assert post(client, "/operator/replay/reset", token, confirm="RESET").status_code == 303
    assert replay.progress(site) == (0, 2)
    headers = {"X-CSRF-Token": token}
    reply = client.post("/api/operator/replay/next", headers=headers, **LOCAL)
    assert (reply.status_code, reply.json["step"]) == (202, 1)
    reply = client.post(
        "/api/operator/replay/reset", json={"confirm": "RESET"}, headers=headers, **LOCAL
    )
    assert reply.json == {"status": "ok"}


def test_live_mode_has_no_replay(config):
    from parking.db import connect, migrate

    live = replace(config, mode="live")
    migrate(live.db_path, "live")
    connect(live.db_path, "live").close()
    client = create_app(live).test_client()
    token = operator(client)
    for path, data in (("next", {}), ("reset", {"confirm": "RESET"})):
        reply = post(client, f"/operator/replay/{path}", token, **data)
        assert reply.status_code == 409 and "live mode" in reply.text
    assert "Reset replay" not in text(client, "/operator")[1]
