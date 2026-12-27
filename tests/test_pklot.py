"""A tiny invented archive with the same structure as PKLot."""

import io
import tarfile

import cv2
import numpy as np
import pytest

from parking.media import check_media
from parking.pklot import SPACES, ImportProblem, import_pklot, read_labels

BAYS = sorted(SPACES.values())


def xml(occupied, move=0, skip=()):
    spaces = "".join(
        f'<space id="{s}" occupied="{int(int(s) % 2 == occupied)}"><contour>'
        + "".join(f'<point x="{x + move}" y="{y}"/>' for x, y in ((0, 0), (9, 0), (9, 9), (0, 9)))
        + "</contour></space>"
        for s in SPACES
        if s not in skip
    )
    return f'<?xml version="1.0"?><parking id="ufpr05">{spaces}</parking>'.encode()


def image(value):
    pixels = np.full((720, 1280, 3), value % 250, np.uint8)
    pixels[:8, : value + 1] = 255  # every picture is different
    return cv2.imencode(".jpg", pixels)[1].tobytes()


def make(path, days, extra=()):
    number = 0
    with tarfile.open(path, "w:gz") as tar:

        def add(name, data):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))

        for name in extra:
            add(name, b"bad")
        link = tarfile.TarInfo("PKLot/PKLot/UFPR05/Sunny/2013-01-01/2013-01-01_00_00_00.jpg")
        link.type, link.linkname = tarfile.SYMTYPE, "../../secret"
        tar.addfile(link)
        for weather, day, move in days:
            for minute in range(20):
                stamp = f"PKLot/PKLot/UFPR05/{weather}/{day}/{day}_10_{minute:02d}_00"
                add(stamp + ".jpg", image(number))
                add(stamp + ".xml", xml(minute % 2, move))
                number += 1


DAYS = [
    (weather, f"2013-0{month}-{day:02d}", 0)
    for month, weather in ((2, "Sunny"), (3, "Cloudy"), (4, "Rainy"))
    for day in (1, 2, 3)
]


def test_import_makes_a_valid_set_with_separate_days(tmp_path):
    make(tmp_path / "a.tar.gz", DAYS, ["../evil.jpg", "PKLot/PKLot/UFPR05/Sunny/../x.jpg"])
    notes = import_pklot(tmp_path / "a.tar.gz", tmp_path / "work", tmp_path / "media")
    report = check_media(tmp_path / "media", BAYS)
    assert report.problems == []
    assert report.files == 120
    assert "calibration: Sunny 2013-02-01" in notes
    assert "unseen: Sunny 2013-02-03" in notes
    assert not any("2013-02-02" in name for name in report.sessions)
    assert not (tmp_path / "evil.jpg").exists()
    assert not (tmp_path / "work" / "2013-01-01_00_00_00.jpg").exists()
    with pytest.raises(ImportProblem, match="not empty"):
        import_pklot(tmp_path / "a.tar.gz", tmp_path / "work", tmp_path / "media")


def test_a_part_rainy_date_stays_whole(tmp_path):
    make(tmp_path / "a.tar.gz", [*DAYS[:8], ("Rainy", "2013-05-01", 0), ("Sunny", "2013-05-01", 0)])
    import_pklot(tmp_path / "a.tar.gz", tmp_path / "work", tmp_path / "media")
    report = check_media(tmp_path / "media", BAYS)
    assert report.sessions["ufpr05-rainy-2013-05-01"] == {"unseen"}
    assert len(report.sessions) == 6


def test_moved_camera_and_mixed_weather_days_are_not_used(tmp_path):
    days = [*DAYS, ("Sunny", "2013-02-09", 20), ("Cloudy", "2013-02-03", 0)]
    make(tmp_path / "a.tar.gz", days)
    notes = import_pklot(tmp_path / "a.tar.gz", tmp_path / "work", tmp_path / "media")
    assert any("2013-02-09" in n and "camera moved" in n for n in notes)
    assert "unseen: Sunny 2013-02-02" in notes


def test_incomplete_download_is_refused(tmp_path):
    make(tmp_path / "a.tar.gz", DAYS[:1])
    whole = (tmp_path / "a.tar.gz").read_bytes()
    (tmp_path / "cut.tar.gz").write_bytes(whole[: len(whole) // 2])
    with pytest.raises(ImportProblem, match="incomplete"):
        import_pklot(tmp_path / "cut.tar.gz", tmp_path / "work", tmp_path / "media")
    assert not (tmp_path / "media").exists()


def test_too_few_days_is_refused(tmp_path):
    make(tmp_path / "a.tar.gz", DAYS[:7])
    with pytest.raises(ImportProblem, match="Rainy"):
        import_pklot(tmp_path / "a.tar.gz", tmp_path / "work", tmp_path / "media")


def test_incomplete_labels_are_skipped():
    assert read_labels(xml(1))[0]["A01"] == "occupied"
    assert read_labels(xml(1, skip=("3",))) is None
    assert read_labels(b"<parking>") is None
    assert read_labels(b"<!DOCTYPE x>" + xml(1)) is None
