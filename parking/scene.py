"""The drawn car park. It only changes how the approved layout looks, never what it says.

Units are about 10 cm. The y axis points down, as on a screen. A car park without a scene file
gets a plain drawing made from its layout.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from .availability import LABELS
from .route import Route, SiteMap

LAYOUTS = Path(__file__).parents[1] / "layouts"
PLAIN_SCALE = 14  # units for one metre in a plain drawing
CORNER = 16  # how round a turn is drawn
Point = tuple[float, float]


@dataclass(frozen=True)
class Scene:
    view: list[float]  # x, y, width, height of the whole drawing
    core: list[float]  # the part a phone shows first
    size: list[float]  # length and width of one bay
    bays: dict[str, list[float]]  # x, y, angle; the car's nose points along the angle
    nodes: dict[str, list[float]]
    bends: dict[str, list[list[float]]] = field(default_factory=dict)  # "M>J": extra points
    roads: list[dict] = field(default_factory=list)
    islands: list[list[list[float]]] = field(default_factory=list)
    plants: list[list[float]] = field(default_factory=list)
    marks: list[list[float]] = field(default_factory=list)  # lane arrows: x, y, angle
    words: list[dict] = field(default_factory=list)
    plain: bool = False
    yard: str = ""  # the paved ground under the bays

    def centre(self, bay: str) -> Point:
        return self.bays[bay][0], self.bays[bay][1]

    def spot(self, bay: str, along: float, across: float) -> Point:
        """A point given in the bay's own directions."""
        x, y, angle = self.bays[bay]
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        return round(x + along * c - across * s, 2), round(y + along * s + across * c, 2)

    def corners(self, bay: str) -> list[Point]:
        a, b = self.size[0] / 2, self.size[1] / 2
        return [self.spot(bay, *p) for p in ((-a, -b), (a, -b), (a, b), (-a, b))]

    def points(self, path: list[str]) -> list[Point]:
        found = [tuple(self.nodes[path[0]])]
        for one, two in zip(path, path[1:], strict=False):
            found += [tuple(p) for p in self.bends.get(f"{one}>{two}", [])]
            found.append(tuple(self.nodes[two]))
        # A junction drawn in the middle of a lane must not look like driving back and forth.
        kept: list[Point] = []
        for n, here in enumerate(found):
            if kept and n + 1 < len(found):
                back = [here[i] - kept[-1][i] for i in (0, 1)]
                on = [found[n + 1][i] - here[i] for i in (0, 1)]
                if back[0] * on[0] + back[1] * on[1] < 0 and back[0] * on[1] == back[1] * on[0]:
                    continue
            kept.append(here)
        return kept

    def road(self, path: list[str], into: str | None = None) -> str:
        """The driving line as an SVG path, with an end at the mouth of the bay if given."""
        points = self.points(path)
        if into:
            points.append(self.spot(into, -self.size[0] / 2 - 3, 0))
        return smooth(points)


def smooth(points: list[Point]) -> str:
    """Straight lines with rounded corners."""
    if len(points) < 2:
        return ""
    out = [f"M{points[0][0]:g} {points[0][1]:g}"]
    for before, here, after in zip(points, points[1:], points[2:], strict=False):
        one, two = math.dist(before, here), math.dist(here, after)
        if not one or not two:
            continue
        r = min(CORNER, one / 2, two / 2)
        ax, ay = here[0] - before[0], here[1] - before[1]
        turn = abs(ax * (after[1] - here[1]) - ay * (after[0] - here[0]))
        if turn < 1e-6 * one * two:
            continue
        start = [here[i] + (before[i] - here[i]) * r / one for i in (0, 1)]
        end = [here[i] + (after[i] - here[i]) * r / two for i in (0, 1)]
        out.append(f"L{start[0]:.2f} {start[1]:.2f}")
        for t in (0.25, 0.5, 0.75, 1):  # short straight pieces, easy to check and to measure
            x, y = (
                (1 - t) ** 2 * start[i] + 2 * t * (1 - t) * here[i] + t * t * end[i] for i in (0, 1)
            )
            out.append(f"L{x:.2f} {y:.2f}")
    out.append(f"L{points[-1][0]:g} {points[-1][1]:g}")
    return "".join(out)


def load_scene(facility: str) -> Scene | None:
    if not re.fullmatch(r"[a-z0-9-]{1,40}", facility):
        return None
    file = LAYOUTS / f"{facility}.scene.json"
    if not file.is_file():
        return None
    data = json.loads(file.read_text(encoding="utf-8"))
    data.pop("about", None)
    return Scene(**data)


def plain_scene(site: SiteMap) -> Scene:
    """Lanes and boxes straight from the layout."""
    k = PLAIN_SCALE
    nodes = {n: [x * k, -y * k] for n, (x, y) in site.nodes.items()}
    bays, size = {}, [2.5 * k, 2.5 * k]
    for name, info in site.bays.items():
        x, y, w, h = info["map"]
        centre, node = [(x + w / 2) * k, -(y + h / 2) * k], nodes[info["node"]]
        bays[name] = [*centre, 0 if centre[0] >= node[0] else 180]
        size = [w * k, h * k]
    xs, ys = (
        [p[i] for p in nodes.values()]
        + [b[i] + s * size[i] / 2 for b in bays.values() for s in (-1, 1)]
        for i in (0, 1)
    )
    view = [min(xs) - 30, min(ys) - 24, max(xs) - min(xs) + 60, max(ys) - min(ys) + 48]
    roads = [
        {"d": smooth([tuple(nodes[a]), tuple(nodes[b])]), "width": 26}
        for a, out in site.lanes.items()
        for b, _ in out
    ]
    x, y = nodes[site.entrance]
    words = [{"text": "Entrance", "at": [x - 8, y + 4], "side": "end"}]
    return Scene(view, view, size, bays, nodes, {}, roads, [], [], [], words, True)


def draw(
    scene: Scene | None,
    site: SiteMap,
    statuses: dict[str, tuple[str, str | None]],
    route: Route | None = None,
    own: str | None = None,
) -> dict:
    """Everything the map template needs. Bays come from the layout, so none can be missing."""
    scene = scene or plain_scene(site)
    bays = []
    for name in site.bays:
        x, y, angle = scene.bays[name]
        status, note = statuses[name]
        # Text stays upright: the number sits near the lane, the sign or car near the nose.
        label = scene.spot(name, -scene.size[0] * 0.35, 0)
        sign = scene.spot(name, scene.size[0] * 0.08, 0)
        bays.append(
            {
                "id": name,
                "zone": site.bays[name]["zone"],
                "status": status,
                "label": LABELS[status],
                "note": note,
                "own": name == own,
                "x": x,
                "y": y,
                "angle": angle,
                "text": label,
                "sign": sign,
            }
        )
    into = route.bay if route and route.bay in scene.bays else None
    return {
        "view": " ".join(f"{v:g}" for v in scene.view),
        "core": " ".join(f"{v:g}" for v in scene.core),
        "size": scene.size,
        "plain": scene.plain,
        "yard": scene.yard,
        "roads": scene.roads,
        "islands": [" ".join(f"{x:g},{y:g}" for x, y in shape) for shape in scene.islands],
        "plants": scene.plants,
        "marks": scene.marks,
        "words": scene.words,
        "bays": bays,
        "begin": scene.nodes[route.path[0] if route else site.entrance],
        "route": scene.road(route.path, into) if route else "",
    }
