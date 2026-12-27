import cv2
import numpy as np
import pytest

from parking import security as sec
from parking.availability import camera_status, snapshot
from parking.clock import to_iso
from parking.web import create_app

from .conftest import START
from .helpers import add_layouts, rows

KEY = "d" * 40


@pytest.fixture
def send(con, config):
    add_layouts(con)
    con.execute("INSERT INTO device (id, facility_id) VALUES ('cam-01', 'demo-lot')")
    now = {"ms": START}
    client = create_app(config, lambda: now["ms"]).test_client()

    def run(body, seq=1, at=START, key=KEY, device="cam-01", sent=None):
        when = to_iso(at)
        signature = sec.device_signature(key, device, str(seq), when, body)
        headers = {
            "X-Device-Id": device,
            "X-Seq": str(seq),
            "X-Captured-At": when,
            "X-Signature": signature,
        }
        reply = client.post(
            "/api/device/stills", data=sent or body, headers=headers, base_url="http://localhost"
        )
        return reply.status_code, (reply.json.get("error") or {}).get("code")

    run.now = now
    return run


def photo(shade=80, size=(1280, 720)):
    return cv2.imencode(".jpg", np.full((size[1], size[0], 3), shade, np.uint8))[1].tobytes()


def test_accepted_repeated_and_delayed(send, con):
    assert send(photo()) == (202, None)
    assert send(photo()) == (200, None)
    send.now["ms"] = START + 9 * 60_000
    assert send(photo(90), 2, START + 5 * 60_000) == (202, None)
    assert rows(con, "SELECT source, device_id, original_capture_ms FROM media ORDER BY id") == [
        ("device", "cam-01", START),
        ("device", "cam-01", START + 5 * 60_000),
    ]
    assert rows(con, "SELECT last_seq, last_seen_ms FROM device") == [(2, START + 9 * 60_000)]


def test_refusals(send, con):
    send(photo(), 5)
    for reply, expected in (
        (send(photo(90), 5), (409, "sequence_reused")),
        (send(photo(90), 4), (409, "sequence_reused")),
        (send(photo(90), 6, key="x" * 40), (401, "bad_signature")),
        (send(photo(90), 6, device="cam-99"), (401, "bad_signature")),
        (send(photo(90), 6, sent=photo(91)), (401, "bad_signature")),
        (send(photo(90)[:3000], 6, sent=photo(90)), (401, "bad_signature")),
        (send(photo(90), 6, START + 5_001), (422, "bad_time")),
        (send(photo(90), 6, START - 600_001), (422, "bad_time")),
        (send(b"x" * (2 * 1024 * 1024 + 1), 6), (413, "too_large")),
    ):
        assert reply == expected
    assert rows(con, "SELECT count(*) FROM media") == [(1,)]
    assert send(b"not a picture", 6) == (415, "unsupported_media")
    assert send(photo(90, (640, 480)), 7) == (422, "bad_image")
    assert send(photo(90), 8) == (202, None)  # a refused image does not block the next one


def test_replay_mode_and_unregistered_camera(config, con):
    from dataclasses import replace

    client = create_app(replace(config, mode="replay")).test_client()
    reply = client.post("/api/device/stills", data=b"x", base_url="http://localhost")
    assert (reply.status_code, reply.json["error"]["code"]) == (409, "wrong_mode")
    client = create_app(config, lambda: START).test_client()
    body, when = photo(), to_iso(START)
    headers = {
        "X-Device-Id": "cam-01",
        "X-Seq": "1",
        "X-Captured-At": when,
        "X-Signature": sec.device_signature(KEY, "cam-01", "1", when, body),
    }
    reply = client.post(
        "/api/device/stills", data=body, headers=headers, base_url="http://localhost"
    )
    assert reply.status_code == 401


def test_camera_health_and_absence(send, con):
    assert camera_status(con, "sample-two", START) is None
    assert camera_status(con, "demo-lot", START) == "never_seen"
    assert snapshot(con, "demo-lot", START).site_status == "unknown"
    send(photo())
    assert camera_status(con, "demo-lot", START + 599_999) == "online"
    assert camera_status(con, "demo-lot", START + 600_000) == "offline"
