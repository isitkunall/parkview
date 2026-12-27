"""Camera layout: check a layout file, save it as a new version, draw it over a photo."""

from __future__ import annotations

import json
import re
import sqlite3
from itertools import combinations
from pathlib import Path

import cv2
import numpy as np

from .db import write_tx

NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,31}")
MAX_OVERLAP = 0.05


class LayoutError(Exception):
    def __init__(self, problems: list[str]) -> None:
        super().__init__("\n".join(problems))
        self.problems = problems


def _number(value: object) -> bool:
    return type(value) in (int, float) and abs(value) < 1e6  # also refuses NaN and true


def _name(value: object) -> bool:
    return isinstance(value, str) and NAME.fullmatch(value) is not None


def _crosses(points: list[list[int]]) -> bool:
    """True if two sides that are not neighbours touch."""

    def turn(a, b, c) -> int:
        value = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        return (value > 0) - (value < 0)

    def between(a, b, c) -> bool:
        return min(a[0], b[0]) <= c[0] <= max(a[0], b[0]) and min(a[1], b[1]) <= c[1] <= max(
            a[1], b[1]
        )

    sides = [(points[i], points[(i + 1) % len(points)]) for i in range(len(points))]
    for i, j in combinations(range(len(sides)), 2):
        if j == i + 1 or (i == 0 and j == len(sides) - 1):
            continue
        (a, b), (c, d) = sides[i], sides[j]
        t = turn(a, b, c), turn(a, b, d), turn(c, d, a), turn(c, d, b)
        if t[0] != t[1] and t[2] != t[3]:
            return True
        ends = ((a, b, c), (a, b, d), (c, d, a), (c, d, b))
        if any(v == 0 and between(*e) for v, e in zip(t, ends, strict=True)):
            return True
    return False


def bay_mask(points: list[list[int]], size: tuple[int, int]) -> np.ndarray:
    mask = np.zeros((size[1], size[0]), np.uint8)
    cv2.fillPoly(mask, [np.array(points, np.int32)], 1)
    return mask


def check_layout(data: object, facility: str) -> list[str]:
    """Every problem found, in plain words. An empty list means the file can be used."""
    if not isinstance(data, dict):
        return ["The file must hold one layout object."]
    problems = []
    if data.get("facility") != facility or not _name(facility):
        problems.append(f"This layout is for '{data.get('facility')}', not '{facility}'.")
    for key in ("name", "camera"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            problems.append(f"'{key}' is missing.")
    size = data.get("image_size")
    if not (isinstance(size, list) and len(size) == 2 and all(type(v) is int for v in size)):
        return [*problems, "'image_size' must be [width, height]."]
    if not all(16 <= v <= 8192 for v in size):
        return [*problems, "'image_size' is out of range."]
    if not re.fullmatch(r"[0-9a-f]{64}", str(data.get("reference_sha256"))):
        problems.append("'reference_sha256' must be the hash of the reference photo.")
    for key in ("nodes", "lanes", "bays"):
        items = data.get(key)
        if not isinstance(items, list) or not items or not all(isinstance(i, dict) for i in items):
            problems.append(f"'{key}' must be a list of entries.")
    if any("must be a list" in p for p in problems):
        return problems

    nodes = set()
    for node in data["nodes"]:
        name = node.get("id")
        if not _name(name) or not _number(node.get("x")) or not _number(node.get("y")):
            problems.append(f"Node '{name}' needs an ID, x and y.")
        elif name in nodes:
            problems.append(f"Node {name} appears twice.")
        else:
            nodes.add(name)
    if data.get("entrance") not in nodes:
        problems.append("'entrance' must be one of the nodes.")

    lanes = set()
    for lane in data["lanes"]:
        ends = (str(lane.get("from")), str(lane.get("to")))
        label = f"Lane {ends[0]} to {ends[1]}"
        if ends[0] not in nodes or ends[1] not in nodes or ends[0] == ends[1]:
            problems.append(f"{label} uses a missing node.")
        if not _number(lane.get("length")) or lane["length"] <= 0:
            problems.append(f"{label} needs a length above zero.")
        if ends in lanes:
            problems.append(f"{label} appears twice.")
        lanes.add(ends)

    unreached = nodes - {end for _, end in lanes}
    if data.get("entrance") in nodes and unreached != {data["entrance"]}:
        problems.append("The entrance must be the only node that no lane leads to.")

    bays, masks = set(), {}
    for bay in data["bays"]:
        name = bay.get("id")
        if not _name(name) or not _name(bay.get("zone")):
            problems.append(f"Bay '{name}' needs an ID and a zone.")
            continue
        if name in bays:
            problems.append(f"Bay {name} appears twice.")
            continue
        bays.add(name)
        if bay.get("kind", "ordinary") not in ("ordinary", "restricted"):
            problems.append(f"Bay {name}: kind must be ordinary or restricted.")
        if bay.get("node") not in nodes:
            problems.append(f"Bay {name} uses a missing node.")
        place = bay.get("map")
        if not (isinstance(place, list) and len(place) == 4 and all(map(_number, place))) or (
            place[2] <= 0 or place[3] <= 0
        ):
            problems.append(f"Bay {name}: map must be [x, y, width, height].")
        points = bay.get("polygon")
        if not isinstance(points, list) or not 4 <= len(points) <= 20:
            problems.append(f"Bay {name}: polygon needs 4 to 20 points.")
        elif not all(
            isinstance(p, list) and len(p) == 2 and all(type(v) is int for v in p) for p in points
        ):
            problems.append(f"Bay {name}: polygon points must be whole pixels.")
        elif not all(0 <= x < size[0] and 0 <= y < size[1] for x, y in points):
            problems.append(f"Bay {name}: polygon leaves the image.")
        elif _crosses(points) or cv2.contourArea(np.array(points, np.int32)) < 100:
            problems.append(f"Bay {name}: polygon crosses itself or is too small.")
        else:
            masks[name] = bay_mask(points, (size[0], size[1]))
    for one, two in combinations(masks, 2):
        shared = int((masks[one] & masks[two]).sum())
        if shared > MAX_OVERLAP * min(int(masks[one].sum()), int(masks[two].sum())):
            problems.append(f"Bays {one} and {two} overlap by more than 5%.")
    return problems


def read_layout(path: Path, facility: str) -> dict:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        raise LayoutError(["The layout file cannot be read as JSON."]) from None
    if problems := check_layout(data, facility):
        raise LayoutError(problems)
    return data


def check_reference(data: dict, photo: bytes) -> np.ndarray:
    """The photo must be the exact reference that the outlines were drawn on."""
    import hashlib

    if hashlib.sha256(photo).hexdigest() != data["reference_sha256"]:
        raise LayoutError(["This is not the reference photo named in the layout."])
    image = cv2.imdecode(np.frombuffer(photo, np.uint8), cv2.IMREAD_COLOR)
    if image is None or [image.shape[1], image.shape[0]] != data["image_size"]:
        raise LayoutError(["The reference photo has the wrong size or cannot be opened."])
    return image


def save_layout(con: sqlite3.Connection, data: dict, facility: str) -> int:
    """Save as the next version and make it current. Returns the version number."""
    if problems := check_layout(data, facility):
        raise LayoutError(problems)
    with write_tx(con):
        con.execute(
            "INSERT INTO facility (id, name) VALUES (?, ?) ON CONFLICT (id) DO NOTHING",
            (facility, data["name"]),
        )
        version = con.execute(
            "SELECT COALESCE(MAX(version), 0) + 1 FROM layout WHERE facility_id = ?", (facility,)
        ).fetchone()[0]
        layout = con.execute(
            "INSERT INTO layout (facility_id, version, image_w, image_h, reference_sha256) "
            "VALUES (?, ?, ?, ?, ?)",
            (facility, version, *data["image_size"], data["reference_sha256"]),
        ).lastrowid
        con.executemany(
            "INSERT INTO node VALUES (?, ?, ?, ?)",
            [(layout, n["id"], n["x"], n["y"]) for n in data["nodes"]],
        )
        con.executemany(
            "INSERT INTO lane (layout_id, from_node, to_node, length) VALUES (?, ?, ?, ?)",
            [(layout, k["from"], k["to"], k["length"]) for k in data["lanes"]],
        )
        for bay in data["bays"]:
            con.execute(
                "INSERT INTO bay VALUES (?, ?, ?, ?) ON CONFLICT (facility_id, id) "
                "DO UPDATE SET zone = excluded.zone, kind = excluded.kind",
                (facility, bay["id"], bay["zone"], bay.get("kind", "ordinary")),
            )
            con.execute(
                "INSERT INTO bay_state (facility_id, bay_id) VALUES (?, ?) ON CONFLICT DO NOTHING",
                (facility, bay["id"]),
            )
            con.execute(
                "INSERT INTO bay_shape VALUES (?, ?, ?, ?, ?, ?)",
                (
                    facility,
                    layout,
                    bay["id"],
                    bay["node"],
                    json.dumps(bay["polygon"]),
                    json.dumps(bay["map"]),
                ),
            )
        # Results from the old camera position must not be used with the new one.
        con.execute(
            "UPDATE facility SET current_layout = ?, current_batch = NULL, version = version + 1 "
            "WHERE id = ?",
            (layout, facility),
        )
    return version


def draw_layout(data: dict, image: np.ndarray) -> np.ndarray:
    """The photo with every outline and bay name, for a person to inspect."""
    picture = image.copy()
    for bay in data["bays"]:
        points = np.array(bay["polygon"], np.int32)
        cv2.polylines(picture, [points], True, (0, 255, 255), 2)
        x, y = points.mean(axis=0).astype(int)
        for colour, width in (((0, 0, 0), 5), ((255, 255, 255), 2)):
            cv2.putText(
                picture, bay["id"], (int(x) - 22, int(y) + 6), 0, 0.7, colour, width, cv2.LINE_AA
            )
    return picture
