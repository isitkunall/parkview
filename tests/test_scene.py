"""The drawn car park must say the same as the approved layout."""

import re

import pytest

from parking import scene
from parking.availability import snapshot
from parking.route import _turn, best_route

from .conftest import START
from .helpers import BAYS, add_layouts, show


@pytest.fixture
def lot(con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    return snapshot(con, "demo-lot", START)


def points(path):
    """Straight pieces of a drawn path, with the rounded corners included."""
    numbers = [float(n) for n in re.findall(r"-?[\d.]+", path)]
    return list(zip(numbers[::2], numbers[1::2], strict=True))


def inside(point, polygon):
    x, y = point
    hit = False
    for (x1, y1), (x2, y2) in zip(polygon, polygon[1:] + polygon[:1], strict=True):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def between(a, b, n=40):
    return [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n) for i in range(n + 1)]


def test_scene_has_exactly_the_layout_bays(lot):
    drawn = scene.load_scene("demo-lot")
    assert set(drawn.bays) == set(lot.site.bays) == set(BAYS)
    assert set(drawn.nodes) == set(lot.site.nodes)


@pytest.mark.parametrize("bay", BAYS)
def test_turns_match_the_layout(lot, bay):
    drawn = scene.load_scene("demo-lot")
    route = best_route(lot.site, [bay])
    way = drawn.points(route.path)

    def first_turn(line, flip):
        for a, b, c in zip(line, line[1:], line[2:], strict=False):
            one, two = (b[0] - a[0], flip * (b[1] - a[1])), (c[0] - b[0], flip * (c[1] - b[1]))
            if (turn := _turn(one, two)) != "straight":
                return turn
        return "straight"

    assert first_turn(route.points, 1) == first_turn(way, -1)  # screens count downwards
    (x0, y0), (x, y), (cx, cy) = way[-2], way[-1], drawn.centre(bay)
    assert x > x0 and abs(y - y0) < 1  # every aisle is driven from left to right
    side = "right" if (x - x0) * (cy - y) - (y - y0) * (cx - x) > 0 else "left"
    assert route.steps[-1].endswith(f"on your {side}.")


@pytest.mark.parametrize("bay", BAYS)
def test_bays_are_passed_in_the_same_order(lot, bay):
    drawn = scene.load_scene("demo-lot")
    zone = [b for b in BAYS if b[0] == bay[0]]
    from_layout = sorted(zone, key=lambda b: best_route(lot.site, [b]).metres)
    from_drawing = sorted(zone, key=lambda b: drawn.centre(b)[0])
    assert from_layout == from_drawing


def test_route_stays_on_lanes(lot):
    drawn = scene.load_scene("demo-lot")
    solid = [drawn.corners(b) for b in BAYS] + drawn.islands
    starts = [None, *(lot.site.bays[b]["node"] for b in BAYS)]
    for start in starts:
        for bay in BAYS:
            route = best_route(lot.site, [bay], start=start)
            line = points(drawn.road(route.path))
            for a, b in zip(line, line[1:], strict=False):
                for spot in between(a, b):
                    assert not any(inside(spot, shape) for shape in solid), (start, bay, spot)


def test_drawing_shows_status_own_and_route(lot):
    route = best_route(lot.site, ["B02"])
    picture = scene.draw(scene.load_scene("demo-lot"), lot.site, lot.bays, route, own="B02")
    bays = {b["id"]: b for b in picture["bays"]}
    assert bays["A03"]["status"] == "available" and not bays["A03"]["own"]
    assert bays["B02"]["own"] and bays["A01"]["status"] == "occupied"
    assert picture["route"].startswith("M")
    # The line ends at the mouth of the bay, not in the middle of the car.
    end = points(picture["route"])[-1]
    x, y = scene.load_scene("demo-lot").centre("B02")
    assert 20 < abs(end[1] - y) < 60 and abs(end[0] - x) < 25
    plain = scene.draw(scene.load_scene("demo-lot"), lot.site, lot.bays)
    assert plain["route"] == "" and not any(b["own"] for b in plain["bays"])


def test_missing_scene_uses_plain_drawing(con):
    add_layouts(con)
    s = snapshot(con, "sample-two", START)
    assert scene.load_scene("sample-two") is None
    route = best_route(s.site, ["C02"])
    picture = scene.draw(None, s.site, s.bays, route, own="C02")
    assert [b["id"] for b in picture["bays"]] == ["C01", "C02", "C03"]
    assert picture["route"] and picture["plain"]


@pytest.mark.parametrize("name", ["../demo-lot", "demo-lot/..", "", "x" * 80])
def test_scene_name_cannot_leave_its_folder(name):
    assert scene.load_scene(name) is None
