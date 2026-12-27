import copy
import hashlib
import json
import math

import cv2
import numpy as np
import pytest

from parking.__main__ import main
from parking.db import connect
from parking.layout import LayoutError, check_layout, check_reference, read_layout, save_layout

PHOTO = cv2.imencode(".png", np.full((720, 1280, 3), 90, np.uint8))[1].tobytes()


def square(x, y=100):
    return [[x, y], [x + 80, y], [x + 80, y + 80], [x, y + 80]]


def sample():
    return {
        "facility": "demo-lot",
        "name": "Test layout",
        "camera": "test",
        "image_size": [1280, 720],
        "reference_sha256": hashlib.sha256(PHOTO).hexdigest(),
        "entrance": "E",
        "nodes": [{"id": "E", "x": 0, "y": 0}, {"id": "P1", "x": 0, "y": 5}],
        "lanes": [{"from": "E", "to": "P1", "length": 5}],
        "bays": [
            {"id": "A03", "zone": "A", "node": "P1", "map": [0, 0, 5, 2], "polygon": square(100)},
            {"id": "B02", "zone": "B", "node": "P1", "map": [6, 0, 5, 2], "polygon": square(300)},
        ],
    }


def test_good_layout():
    assert check_layout(sample(), "demo-lot") == []


@pytest.mark.parametrize(
    ("place", "value", "message"),
    [
        (("facility",), "sample-two", "not 'demo-lot'"),
        (("image_size",), [1280], "image_size"),
        (("reference_sha256",), "abc", "reference_sha256"),
        (("entrance",), "X", "entrance"),
        (("nodes",), [], "nodes"),
        (("nodes", 1, "id"), "E", "appears twice"),
        (("nodes", 1, "x"), math.nan, "needs an ID"),
        (("lanes", 0, "to"), "Z", "missing node"),
        (("lanes", 0, "length"), 0, "above zero"),
        (("lanes", 0, "length"), True, "above zero"),
        (("bays", 1, "id"), "A03", "A03 appears twice"),
        (("bays", 1, "id"), "<b>", "needs an ID"),
        (("bays", 1, "node"), "Z", "missing node"),
        (("bays", 1, "map"), [0, 0, 0, 1], "map must be"),
        (("bays", 1, "polygon"), square(300)[:3], "4 to 20 points"),
        (("bays", 1, "polygon"), square(1250), "leaves the image"),
        (("bays", 1, "polygon"), [[1.5, 2]] * 4, "whole pixels"),
        (("bays", 1, "polygon"), [[300, 100], [380, 180], [380, 100], [300, 180]], "crosses"),
        (("bays", 1, "polygon"), square(170), "overlap"),
    ],
)
def test_bad_layouts_are_refused(place, value, message):
    data = sample()
    target = data
    for step in place[:-1]:
        target = target[step]
    target[place[-1]] = value
    assert any(message in p for p in check_layout(data, "demo-lot"))


def test_small_overlap_is_allowed():
    data = sample()
    data["bays"][1]["polygon"] = square(178)
    assert check_layout(data, "demo-lot") == []


def test_reference_must_match():
    assert check_reference(sample(), PHOTO).shape == (720, 1280, 3)
    with pytest.raises(LayoutError, match="not the reference"):
        check_reference(sample(), PHOTO + b"x")
    small = cv2.imencode(".png", np.zeros((480, 640, 3), np.uint8))[1].tobytes()
    data = sample() | {"reference_sha256": hashlib.sha256(small).hexdigest()}
    with pytest.raises(LayoutError, match="wrong size"):
        check_reference(data, small)


def test_new_version_keeps_the_old_one_and_clears_results(con):
    con.execute("UPDATE bay_state SET is_blocked = 1 WHERE bay_id = 'A03'")
    assert save_layout(con, sample(), "demo-lot") == 1
    assert save_layout(con, sample(), "demo-lot") == 2
    assert con.execute("SELECT count(*) FROM bay_shape").fetchone()[0] == 4
    site = con.execute("SELECT * FROM facility WHERE id = 'demo-lot'").fetchone()
    current = con.execute("SELECT version FROM layout WHERE id = ?", (site["current_layout"],))
    assert current.fetchone()["version"] == 2
    assert site["current_batch"] is None
    kept = con.execute("SELECT is_blocked FROM bay_state WHERE bay_id = 'A03'").fetchone()
    assert kept["is_blocked"] == 1


def test_bad_layout_saves_nothing(con):
    data = copy.deepcopy(sample())
    data["bays"][1]["node"] = "Z"
    with pytest.raises(LayoutError):
        save_layout(con, data, "demo-lot")
    assert con.execute("SELECT count(*) FROM layout").fetchone()[0] == 0


def test_commands(tmp_path, capsys):
    from .test_config import write

    file, photo = tmp_path / "layout.json", tmp_path / "photo.png"
    file.write_text(json.dumps(sample()), encoding="utf-8")
    photo.write_bytes(PHOTO)
    settings = str(write(tmp_path))
    assert main(["migrate", "--config", settings]) == 0
    assert main(["show-layout", str(file), "demo-lot", str(photo), str(tmp_path / "o.jpg")]) == 0
    assert cv2.imread(str(tmp_path / "o.jpg")).shape == (720, 1280, 3)
    command = ["import-layout", str(file), "demo-lot", str(photo), "--config", settings]
    assert main(command) == 0
    db = connect(tmp_path / "data" / "test" / "parking.db", "test")
    assert db.execute("SELECT count(*) FROM bay").fetchone()[0] == 2
    db.close()
    command[2] = "sample-two"
    assert main(command) == 2
    assert "not 'sample-two'" in capsys.readouterr().err
    file.write_text("{", encoding="utf-8")
    with pytest.raises(LayoutError, match="JSON"):
        read_layout(file, "demo-lot")
