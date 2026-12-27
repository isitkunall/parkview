import io

import cv2
import numpy as np
import pytest

from parking import intake
from parking.intake import IntakeError, store_media
from parking.layout import save_layout

from .conftest import START
from .test_layout import sample


def photo(shade=50, size=(1280, 720), ending=".jpg"):
    return cv2.imencode(ending, np.full((size[1], size[0], 3), shade, np.uint8))[1].tobytes()


def clip(tmp_path, size=(1280, 720)):
    path = tmp_path / "made.avi"
    video = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, size)
    for shade in (10, 20):
        video.write(np.full((size[1], size[0], 3), shade, np.uint8))
    video.release()
    return path.read_bytes()


@pytest.fixture
def add(con, tmp_path):
    save_layout(con, sample(), "demo-lot")

    def run(data, **changes):
        options = {
            "facility": "demo-lot",
            "kind": "still",
            "source": "operator",
            "capture_ms": START,
            "now": START,
        }
        return store_media(con, tmp_path / "media", stream=io.BytesIO(data), **options | changes)

    run.folder = tmp_path / "media"
    return run


def test_good_photo_is_saved_but_offers_nothing(add, con):
    media = add(photo())
    row = con.execute("SELECT * FROM media WHERE id = ?", (media,)).fetchone()
    assert (add.folder / row["stored_name"]).read_bytes() == photo()
    assert row["original_capture_ms"] == START
    assert con.execute("SELECT count(*) FROM batch").fetchone()[0] == 0
    assert con.execute("SELECT current_batch FROM facility").fetchone()[0] is None


def test_png_and_clip(add, tmp_path):
    assert add(photo(ending=".png"))
    assert add(clip(tmp_path), kind="clip")
    assert {p.suffix for p in add.folder.iterdir()} == {".png", ".avi"}


HUGE = b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + (60_000).to_bytes(4, "big") * 2 + b"\x08\x02" * 9


@pytest.mark.parametrize(
    ("data", "changes", "code"),
    [
        (photo()[: len(photo()) // 3], {}, "bad_image"),
        (b"\xff\xd8\xff" + b"junk" * 50, {}, "bad_image"),
        (b"", {}, "bad_image"),
        (HUGE, {}, "bad_image"),
        (photo(size=(640, 480)), {}, "bad_image"),
        (photo(size=(720, 1280)), {}, "bad_image"),
        (b"<html>", {}, "unsupported_media"),
        (photo(), {"kind": "clip"}, "unsupported_media"),
        (b"RIFF0000AVI " + b"x" * 99, {"kind": "clip"}, "bad_image"),
        (photo(), {"capture_ms": START + 5_001}, "bad_time"),
        (photo(), {"capture_ms": 0}, "bad_time"),
        (photo(), {"facility": "sample-two"}, "not_found"),
        (photo(), {"facility": "nowhere"}, "not_found"),
    ],
)
def test_refusals_leave_nothing_behind(add, con, data, changes, code):
    with pytest.raises(IntakeError) as error:
        add(data, **changes)
    assert error.value.code == code
    assert str(add.folder) not in str(error.value)
    assert con.execute("SELECT count(*) FROM media").fetchone()[0] == 0
    assert not add.folder.exists() or not list(add.folder.iterdir())


def test_too_large_stops_early(add, monkeypatch):
    monkeypatch.setitem(intake.LIMITS, "still", 1000)
    with pytest.raises(IntakeError) as error:
        add(photo())
    assert error.value.code == "too_large"
    assert not list(add.folder.iterdir())


def test_same_picture_with_a_newer_time_is_refused(add):
    first = add(photo())
    for time in (START, START - 300_000):
        with pytest.raises(IntakeError) as error:
            add(photo(), capture_ms=time)
        assert (error.value.code, error.value.media_id) == ("duplicate", first)
    assert len(list(add.folder.iterdir())) == 1


def test_failed_save_removes_the_file(add, con):
    with pytest.raises(Exception, match="FOREIGN KEY"):
        add(photo(), source="device", device="unknown-device")
    assert not list(add.folder.iterdir())


def test_no_raspberry_pi_code():
    """Team rule: the laptop analyses images. A Raspberry Pi is never used."""
    import re
    from pathlib import Path

    root = Path(__file__).parents[1]
    files = [*root.glob("parking/**/*.py"), *root.glob("scripts/*"), *root.glob("*.t[xo]*")]
    assert len(files) > 10
    for file in files:
        text = file.read_text(encoding="utf-8")
        assert not re.search(r"raspberry|picamera|RPi\b|gpiozero|libcamera", text, re.I), file.name
