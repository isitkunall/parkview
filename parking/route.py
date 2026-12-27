"""Shortest permitted route to a bay, with text made from the same path."""

from __future__ import annotations

import heapq
import json
import math
import sqlite3
from dataclasses import dataclass, field

ORDINALS = "first second third fourth fifth sixth seventh eighth ninth tenth".split()
STRAIGHT_DEGREES = 20


@dataclass(frozen=True)
class SiteMap:
    entrance: str
    nodes: dict[str, tuple[float, float]]
    lanes: dict[str, list[tuple[str, float]]]
    bays: dict[str, dict] = field(default_factory=dict)  # id -> zone, node, map


@dataclass(frozen=True)
class Route:
    bay: str
    zone: str
    metres: float
    path: list[str]
    points: list[tuple[float, float]]
    steps: list[str]


def load_map(con: sqlite3.Connection, layout: int) -> SiteMap:
    nodes = {
        r["id"]: (r["x"], r["y"])
        for r in con.execute("SELECT * FROM node WHERE layout_id = ?", (layout,))
    }
    lanes: dict[str, list[tuple[str, float]]] = {name: [] for name in nodes}
    arrived = set()
    for r in con.execute("SELECT * FROM lane WHERE layout_id = ?", (layout,)):
        arrived.add(r["to_node"])
        if r["is_open"]:
            lanes[r["from_node"]].append((r["to_node"], r["length"]))
    bays = {
        r["id"]: {"zone": r["zone"], "node": r["node_id"], "map": json.loads(r["map_json"])}
        for r in con.execute(
            "SELECT b.id, b.zone, s.node_id, s.map_json FROM bay_shape s JOIN bay b "
            "ON b.facility_id = s.facility_id AND b.id = s.bay_id WHERE s.layout_id = ? "
            "ORDER BY b.id",
            (layout,),
        )
    }
    # The entrance is the one node that no lane leads to.
    starts = sorted(set(nodes) - arrived)
    return SiteMap(starts[0] if starts else sorted(nodes)[0], nodes, lanes, bays)


def distances(site: SiteMap, start: str) -> dict[str, tuple[float, list[str]]]:
    """Shortest distance and path to every node that can be reached."""
    done: dict[str, tuple[float, list[str]]] = {}
    queue = [(0.0, [start])]
    while queue:
        metres, path = heapq.heappop(queue)
        if path[-1] in done:
            continue
        done[path[-1]] = (metres, path)
        for nxt, length in site.lanes[path[-1]]:
            if nxt not in done:
                heapq.heappush(queue, (metres + length, [*path, nxt]))
    return done


def _turn(before: tuple[float, float], after: tuple[float, float]) -> str:
    cross = before[0] * after[1] - before[1] * after[0]
    dot = before[0] * after[0] + before[1] * after[1]
    angle = math.degrees(math.atan2(cross, dot))
    if abs(angle) < STRAIGHT_DEGREES:
        return "straight"
    return "left" if angle > 0 else "right"


def _heading(site: SiteMap, one: str, two: str) -> tuple[float, float]:
    (x1, y1), (x2, y2) = site.nodes[one], site.nodes[two]
    return x2 - x1, y2 - y1


def _first_turn(site: SiteMap, path: list[str]) -> str:
    for a, b, c in zip(path, path[1:], path[2:], strict=False):
        turn = _turn(_heading(site, a, b), _heading(site, b, c))
        if turn != "straight":
            return turn
    return "straight"


def zone_turn(site: SiteMap, zone: str) -> str:
    """Which way the entrance arrow for a zone points: left, right or straight."""
    route = best_route(site, [b for b, info in site.bays.items() if info["zone"] == zone])
    return _first_turn(site, route.path) if route else "straight"


def _steps(site: SiteMap, bay: str, path: list[str], start: str) -> list[str]:
    zone, node = site.bays[bay]["zone"], site.bays[bay]["node"]
    steps = []
    if start == site.entrance:
        turn = _first_turn(site, path)
        steps.append(
            f"Drive straight ahead into Zone {zone}."
            if turn == "straight"
            else f"At the junction turn {turn} into Zone {zone}."
        )
    elif site.lanes[site.entrance] and site.lanes[site.entrance][0][0] in path[1:]:
        steps.append(
            f"Continue ahead, follow the return lane to the junction, then turn into Zone {zone}."
        )
    else:
        steps.append("Continue ahead.")

    def side(name: str) -> str:
        at = site.bays[name]["node"]
        index = path.index(at)
        before = path[index - 1] if index else at
        # At the first stop in an aisle, look along the aisle rather than into the turn.
        ahead = [n for n, _ in site.lanes[at] if n in {b["node"] for b in site.bays.values()}]
        way = _heading(site, at, ahead[0]) if ahead else _heading(site, before, at)
        x, y, w, h = site.bays[name]["map"]
        nx, ny = site.nodes[at]
        to_bay = (x + w / 2 - nx, y + h / 2 - ny)
        return "left" if way[0] * to_bay[1] - way[1] * to_bay[0] > 0 else "right"

    where = side(bay)
    passed = [
        name
        for stop in path[1:]
        for name, info in site.bays.items()
        if info["node"] == stop and info["zone"] == zone and side(name) == where
    ]
    place = passed.index(bay) if node in path[1:] else 0
    steps.append(f"{bay} is the {ORDINALS[place]} bay on your {where}.")
    return steps


def best_route(site: SiteMap, choices: list[str], start: str | None = None) -> Route | None:
    """Nearest of the given bays. Ties go to the lower bay ID. None if none can be reached."""
    start = start or site.entrance
    reached = distances(site, start)
    ranked = sorted(
        (round(reached[site.bays[b]["node"]][0], 6), b)
        for b in choices
        if site.bays[b]["node"] in reached
    )
    if not ranked:
        return None
    metres, bay = ranked[0]
    path = reached[site.bays[bay]["node"]][1]
    return Route(
        bay,
        site.bays[bay]["zone"],
        metres,
        path,
        [site.nodes[n] for n in path],
        _steps(site, bay, path, start),
    )


def reachable(site: SiteMap) -> set[str]:
    found = distances(site, site.entrance)
    return {bay for bay, info in site.bays.items() if info["node"] in found}
