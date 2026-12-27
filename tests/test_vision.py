"""Drawn scenes test the logic. Real accuracy is measured separately in docs/pilot.md."""

import csv
from dataclasses import replace

import cv2
import numpy as np
import pytest

from parking.measure import calibrate, evaluate, passes, rates, write_report
from parking.media import FILE_COLUMNS, LABEL_COLUMNS
from parking.vision import BayResult, Camera, Detector, Result, Settings, VisionError

from .test_layout import sample

PATCHES = {"one": [40, 500, 80, 80], "two": [600, 500, 80, 80], "three": [1000, 300, 80, 80]}
BAYS = {"A03": (100, 100), "B02": (300, 100)}


def scene(cars=(), seed=1, move=0):
    """Rough ground, three fixed objects and striped blocks as cars."""
    ground = np.random.default_rng(seed).normal(95, 4, (720, 1280))
    picture = np.clip(ground, 0, 255).astype(np.uint8)
    for number, (x, y, _, _) in enumerate(PATCHES.values()):
        cv2.circle(picture, (x + 40 + move, y + 40), 20 + 5 * number, 220, 6)
        cv2.rectangle(picture, (x + 15 + move, y + 10), (x + 60 + move, y + 70), 30, 3)
    for bay in cars:
        x, y = BAYS[bay]
        for step in range(0, 80, 12):
            cv2.rectangle(picture, (x + step, y), (x + step + 5, y + 80), 230, -1)
    return cv2.cvtColor(picture, cv2.COLOR_GRAY2BGR)


@pytest.fixture(scope="module")
def detector():
    camera = Camera(sample(), scene(), PATCHES)
    full = camera.features(cv2.GaussianBlur(scene(BAYS)[:, :, 0], (3, 3), 0))
    edge, area = np.mean([np.subtract(full[b], camera.empty[b]) for b in BAYS], axis=0)
    settings = Settings(camera.roi, edge, area, 0.3, 0.5, 60, 10, 0.8, PATCHES)
    return Detector(camera, settings)


def states(result):
    return {bay: r.state for bay, r in result.bays.items()}


def test_empty_and_occupied(detector):
    assert states(detector.analyse(scene(seed=2))) == {"A03": "vacant", "B02": "vacant"}
    result = detector.analyse(scene(["B02"], seed=2))
    assert states(result) == {"A03": "vacant", "B02": "occupied"}
    assert result.roi == detector.camera.roi
    assert detector.analyse(scene(["B02"], seed=2)) == result  # same picture, same answer


def test_half_a_car_is_uncertain(detector):
    picture = scene(["A03"], seed=2)
    picture[100:180, 135:185] = scene(seed=2)[100:180, 135:185]
    result = detector.analyse(picture)
    assert states(result) == {"A03": "uncertain", "B02": "vacant"}
    assert result.bays["A03"].reason == "between_limits"


@pytest.mark.parametrize("part", [slice(100, 180), slice(140, 185)])
def test_covered_bay_is_uncertain_and_others_continue(detector, part):
    picture = scene(seed=2)
    picture[part, 95:185] = 90  # plain sheet over all or half of A03
    result = detector.analyse(picture)
    assert result.bays["A03"].reason == "covered"
    assert states(result) == {"A03": "uncertain", "B02": "vacant"}


def noise():
    return np.random.default_rng(5).integers(0, 255, (720, 1280, 3), np.uint8)


@pytest.mark.parametrize(
    ("picture", "reason"),
    [
        ((scene() * 0.3).astype(np.uint8), "too_dark"),
        (cv2.GaussianBlur(scene(), (0, 0), 6), "blurred"),
        (scene(move=12), "camera_moved"),
        (scene(move=200), "view_not_recognised"),
        (noise(), "view_not_recognised"),
    ],
)
def test_bad_picture_gives_no_bay_results(detector, picture, reason):
    result = detector.analyse(picture)
    assert (result.reason, result.bays) == (reason, {})


def test_small_camera_drift_is_accepted(detector):
    assert detector.analyse(scene(move=5)).reason == ""


def test_wrong_size_or_layout_is_refused(detector):
    with pytest.raises(VisionError, match="size"):
        detector.analyse(np.zeros((480, 640, 3), np.uint8))
    with pytest.raises(VisionError, match="another layout"):
        Detector(detector.camera, replace(detector.settings, roi="old"))


def test_clip_needs_four_of_five(detector):
    def frame(letter):
        state = {"v": "vacant", "o": "occupied", "u": "uncertain"}[letter]
        return Result("", {b: BayResult(state, 0.1, "") for b in BAYS}, 0.0)

    def vote(text):
        parts = [Result("blurred") if x == "x" else frame(x) for x in text]
        result = detector.combine(parts)
        return result.reason or result.bays["A03"].state

    assert vote("vvvvv") == vote("vvvvo") == vote("xvvvv") == "vacant"
    assert vote("oooov") == "occupied"
    assert vote("vvuoo") == vote("vvvou") == vote("xvvvu") == vote("uuuuu") == "uncertain"
    assert vote("xxvvv") == "blurred"
    assert detector.combine([frame("v")] * 3).reason == "too_few_frames"


def test_settings_file(detector, tmp_path):
    path = tmp_path / "vision.json"
    detector.settings.save(path)
    assert Settings.load(path) == detector.settings
    path.write_text(path.read_text().replace("opencv-edges-1", "other"))
    with pytest.raises(VisionError):
        Settings.load(path)
    path.write_text("{")
    with pytest.raises(VisionError):
        Settings.load(path)


def test_rates_match_the_worked_example():
    from collections import Counter

    names = {"V": "vacant", "O": "occupied", "U": "uncertain"}
    given = {"VV": 40, "VO": 3, "VU": 7, "OV": 2, "OO": 44, "OU": 4}
    values = rates(Counter({(names[k[0]], names[k[1]]): n for k, n in given.items()}))
    assert [round(v * 100, 1) for v in values.values()] == [95.2, 4.0, 89.0, 80.0]
    assert not passes(values)
    assert rates(Counter())["coverage"] is None
    assert not passes(rates(Counter()))


def test_calibration_uses_only_its_own_set(tmp_path):
    files, labels = [], []
    for group in ("calibration", "unseen"):
        for seed in range(6):
            name = f"{group}{seed}.png"
            cars = list(BAYS)[: seed % 3]
            picture = scene(cars, seed + 10)
            # Unseen labels are deliberately wrong, so using them would change the result.
            (tmp_path / name).write_bytes(cv2.imencode(".png", picture)[1].tobytes())
            files.append([name, "", "photo", group, group, "", "", "", ""])
            for bay in BAYS:
                full = (bay in cars) == (group == "calibration")
                labels.append([name, bay, "occupied" if full else "vacant", "test"])
    for name, head, rows in (
        ("manifest.csv", FILE_COLUMNS, files),
        ("labels.csv", LABEL_COLUMNS, labels),
    ):
        with (tmp_path / name).open("w", newline="") as file:
            csv.writer(file).writerows([head, *rows])
    camera = Camera(sample(), scene(), PATCHES)
    settings = calibrate(camera, tmp_path, PATCHES)
    report = evaluate(Detector(camera, settings), tmp_path, "calibration")
    assert report["targets_met"]
    assert report["pictures"] == 6
    wrong = evaluate(Detector(camera, settings), tmp_path, "unseen")
    assert not wrong["targets_met"]
    assert len(wrong["false_offers"]) > 0
    write_report(report, tmp_path / "r.json")
    with pytest.raises(FileExistsError):
        write_report(wrong, tmp_path / "r.json")
