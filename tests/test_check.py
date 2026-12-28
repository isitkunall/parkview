"""Staff check a parking pass: typed code, picture, and a simulated laptop camera."""

import io

import cv2
import numpy as np
import pytest
import segno
from playwright.sync_api import expect, sync_playwright

from parking import passes
from parking.web import create_app

from .conftest import PASSPHRASE, START
from .helpers import add_layouts, rows, service, show
from .test_access import LOCAL
from .test_bookings import Phone
from .test_pages import operator

SECRET = "k" * 40


@pytest.fixture
def app(config, con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    return create_app(config, lambda: START)


def code_of(con):
    return passes.pass_code(SECRET, rows(con, "SELECT id FROM allocation")[0][0])


def picture(text):
    out = io.BytesIO()
    segno.make(text, error="m", micro=False).save(out, kind="png", scale=8, border=6)
    return out.getvalue()


def send(client, token, **form):
    return client.post("/operator/check", data={"token": token, **form}, **LOCAL)


def test_typed_code_and_picture(app, con):
    held = Phone(app).hold()
    code = passes.show_code(code_of(con))
    client = app.test_client()
    token = operator(client)
    first = send(client, token, code=code.lower()).text
    assert "Valid pass" in first and held["bay"] in first
    link = f"http://192.168.1.20:8000/pass/{code}"
    second = send(client, token, picture=(io.BytesIO(picture(link)), "pass.png")).text
    assert "Already checked" in second and "10:00" in second
    assert "Not our pass" in send(client, token, code="AAAA-AAAA").text
    blank = cv2.imencode(".png", np.full((99, 99), 200, np.uint8))[1].tobytes()
    nothing = send(client, token, picture=(io.BytesIO(blank), "x.png")).text
    assert "No QR found" in nothing


def test_only_operator_can_check(app, con):
    phone = Phone(app)
    phone.hold()
    for path in ("/operator/check", "/api/operator/check"):
        reply = phone.client.post(
            path,
            data={"code": passes.show_code(code_of(con))},
            headers={"X-CSRF-Token": phone.token},
            **LOCAL,
        )
        assert reply.status_code == 401
    assert rows(con, "SELECT count(*) FROM pass_check") == [(0,)]


def test_picture_is_not_kept(app, con, config):
    Phone(app).hold()
    client = app.test_client()
    token = operator(client)
    before = {p for p in config.data_dir.rglob("*") if p.is_file()}
    send(client, token, picture=(io.BytesIO(picture("hello")), "pass.png"))
    after = {p for p in config.data_dir.rglob("*") if p.is_file()}
    assert {p.name for p in after - before} <= {"parking.db-wal", "parking.db-shm"}
    assert rows(con, "SELECT count(*) FROM media WHERE source = 'operator' AND kind = 'pass'") == [
        (0,)
    ]


def login(page):
    page.goto("/operator/login")
    page.get_by_label("Passphrase").fill(PASSPHRASE)
    page.get_by_role("button", name="Log in").click()
    page.goto("/operator/check")


def browse(app, work, *args):
    with service(app) as base, sync_playwright() as play:
        browser = play.chromium.launch(channel="msedge", args=list(args))
        page = browser.new_context(base_url=base).new_page()
        login(page)
        work(page)
        browser.close()


def test_scan_with_simulated_camera(app, con, tmp_path):
    held = Phone(app).hold()
    code = passes.show_code(code_of(con))
    grey = cv2.imdecode(
        np.frombuffer(picture(f"http://192.168.1.20:8000/pass/{code}"), np.uint8), 0
    )
    frame = np.full((480, 640), 120, np.uint8)
    size = 400
    frame[40 : 40 + size, 120 : 120 + size] = cv2.resize(grey, (size, size), interpolation=0)
    film = tmp_path / "pass.y4m"
    plain = np.full(480 * 640 // 2, 128, np.uint8).tobytes()
    film.write_bytes(
        b"YUV4MPEG2 W640 H480 F10:1 Ip A1:1 C420jpeg\n"
        + (b"FRAME\n" + frame.tobytes() + plain) * 10
    )

    def work(page):
        page.get_by_role("button", name="Start camera").click()
        expect(page.locator("[data-result] h2")).to_have_text("Valid pass", timeout=15000)
        expect(page.locator(".result-bay")).to_contain_text(held["bay"])
        page.wait_for_timeout(2500)  # the same pass stays in view: still one clear answer
        expect(page.locator("[data-result] h2")).to_have_text("Valid pass")
        page.get_by_role("button", name="Stop camera").click()
        expect(page.locator("[data-camera-text]")).to_have_text("The camera is off.")

    browse(
        app,
        work,
        "--use-fake-ui-for-media-stream",
        "--use-fake-device-for-media-stream",
        f"--use-file-for-fake-video-capture={film}",
    )


def test_no_camera_shows_typed_code(app, con):
    Phone(app).hold()

    def work(page):
        page.evaluate(
            "navigator.mediaDevices.getUserMedia = () => Promise.reject(new Error('none')); 0"
        )
        page.get_by_role("button", name="Start camera").click()
        expect(page.locator("[data-camera-text]")).to_contain_text("Type the code")
        page.get_by_label("Pass code").fill(passes.show_code(code_of(con)))
        page.get_by_role("button", name="Check code").click()
        expect(page.locator("[data-result] h2")).to_have_text("Valid pass")

    browse(app, work)


def test_live_camera_reads_the_sign(app, tmp_path):
    """The camera is simulated with a film of the sign. A real phone is a separate check."""
    with service(app) as base, sync_playwright() as play:
        grey = cv2.imdecode(np.frombuffer(picture(f"{base}/f/b7-lot"), np.uint8), 0)
        frame = np.full((480, 640), 120, np.uint8)
        frame[40:440, 120:520] = cv2.resize(grey, (400, 400), interpolation=0)
        rest = np.full(480 * 640 // 2, 128, np.uint8).tobytes()
        film = tmp_path / "sign.y4m"
        film.write_bytes(
            b"YUV4MPEG2 W640 H480 F10:1 Ip A1:1 C420jpeg\n"
            + (b"FRAME\n" + frame.tobytes() + rest) * 10
        )
        browser = play.chromium.launch(
            channel="msedge",
            args=[
                "--use-fake-ui-for-media-stream",
                "--use-fake-device-for-media-stream",
                f"--use-file-for-fake-video-capture={film}",
            ],
        )
        page = browser.new_context(base_url=base).new_page()
        page.goto("/scan")
        page.get_by_role("button", name="Start camera").click()
        expect(page).to_have_url(f"{base}/f/b7-lot", timeout=15000)
        browser.close()


def test_late_answer_does_not_undo_stop(app):
    """A picture is still being read when staff stop the camera."""

    def work(page):
        waiting = []
        page.route("**/api/operator/check", waiting.append)
        page.get_by_role("button", name="Start camera").click()
        for _ in range(100):
            if waiting:
                break
            page.wait_for_timeout(50)
        page.get_by_role("button", name="Stop camera").click()
        with page.expect_response("**/api/operator/check"):
            waiting[0].continue_()
        page.wait_for_timeout(300)
        expect(page.locator("[data-camera-text]")).to_have_text("The camera is off.")

    browse(app, work, "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream")
