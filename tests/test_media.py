"""Drawn images only. These test the checker, not detection accuracy."""

import csv

import cv2
import numpy as np
import pytest

from parking.__main__ import main
from parking.media import FILE_COLUMNS, LABEL_COLUMNS, check_media, file_hash

BAYS = ["A01", "A02"]


def picture(path, shade, size=(1280, 720)):
    image = np.full((size[1], size[0], 3), shade, np.uint8)
    path.write_bytes(cv2.imencode(".png", image)[1].tobytes())


@pytest.fixture
def media(tmp_path):
    files, labels = [], []
    for number, group in ((1, "calibration"), (2, "unseen")):
        path = tmp_path / f"s{number}.png"
        picture(path, number * 40)
        files.append(
            {
                "file": path.name,
                "sha256": file_hash(path),
                "kind": "photo",
                "session": f"s{number}",
                "set": group,
                "captured_at": "2026-12-26T10:00:00+05:30",
                "source": "drawn for a test",
                "permission": "own work",
                "masked": "not needed",
            }
        )
        for bay, state in zip(BAYS, ("vacant", "occupied"), strict=True):
            labels.append({"file": path.name, "bay": bay, "state": state, "labelled_by": "test"})
    return tmp_path, files, labels


def save(folder, files, labels):
    for name, columns, rows in (
        ("manifest.csv", FILE_COLUMNS, files),
        ("labels.csv", LABEL_COLUMNS, labels),
    ):
        with (folder / name).open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, columns)
            writer.writeheader()
            writer.writerows(rows)


def problems(media):
    save(*media)
    return " | ".join(check_media(media[0], BAYS).problems)


def test_good_set(media):
    save(*media)
    report = check_media(media[0], BAYS)
    assert report.problems == []
    assert report.files == 2
    assert report.states["unseen"] == {"vacant": 1, "occupied": 1}


@pytest.mark.parametrize(
    ("column", "value", "message"),
    [
        ("sha256", "0" * 64, "file changed"),
        ("session", "s2", "both calibration and unseen"),
        ("permission", "", "permission is empty"),
        ("masked", "", "masked"),
        ("captured_at", "2026-12-26T10:00:00", "captured_at"),
        ("kind", "clip", "kind"),
        ("file", "../s1.png", "inside this folder"),
        ("file", "gone.png", "file is missing"),
        ("file", "s2.png", "listed twice"),
    ],
)
def test_bad_manifest(media, column, value, message):
    media[1][0][column] = value
    assert message in problems(media)


def test_bad_files(media):
    folder, files, _ = media
    picture(folder / "s1.png", 80)  # now identical to s2
    files[0]["sha256"] = file_hash(folder / "s1.png")
    assert "same content" in problems(media)
    picture(folder / "s1.png", 90, (640, 480))
    assert "640 x 480" in problems(media)
    (folder / "s1.png").write_bytes(b"not an image")
    assert "cannot be opened" in problems(media)
    picture(folder / "extra.png", 10)
    assert "extra.png: not listed" in problems(media)


def test_bad_labels(media):
    folder, files, labels = media
    assert "no label for A02" in problems((folder, files, labels[:1] + labels[2:]))
    assert "labelled twice" in problems((folder, files, [*labels, labels[0]]))
    assert "unknown file" in problems((folder, files, [*labels, {**labels[0], "bay": "Z9"}]))
    all_vacant = [{**row, "state": "vacant"} for row in labels]
    assert "unseen set has no occupied" in problems((folder, files, all_vacant))


def test_clip_is_opened(media):
    folder, files, labels = media
    path = folder / "s1.avi"
    video = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), 5, (1280, 720))
    for shade in (10, 20, 30):
        video.write(np.full((720, 1280, 3), shade, np.uint8))
    video.release()
    (folder / "s1.png").unlink()
    files[0].update(file="s1.avi", kind="clip", sha256=file_hash(path))
    for row in labels[:2]:
        row["file"] = "s1.avi"
    assert problems(media) == ""


def test_command_reports_missing_media(tmp_path, capsys):
    assert main(["check-media", str(tmp_path), "--bays", "A01"]) == 1
    assert "manifest.csv is missing" in capsys.readouterr().out


def test_command_accepts_a_good_set(media, capsys):
    save(*media)
    assert main(["check-media", str(media[0]), "--bays", *BAYS]) == 0
    assert "No problems found" in capsys.readouterr().out
