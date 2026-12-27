"""The public website: homepage, finding a car park, how it works, impact, help and about."""

from __future__ import annotations

import json
import math
from datetime import date
from functools import cache
from pathlib import Path
from types import SimpleNamespace

from flask import Flask, Response, redirect, request, url_for

from .availability import LABELS
from .bookings import STAY
from .common import ApiError, database
from .pages import STAYS, wanted_stay
from .route import SiteMap, best_route
from .scene import draw, load_scene
from .worker import worker_alive

DATA = Path(__file__).parent / "data"
LAYOUTS = Path(__file__).parents[1] / "layouts"
DEMO = "demo-lot"
SAID = {"vacant": "available", "occupied": "occupied", "uncertain": "uncertain"}
STAGE = (1280, 720)  # the camera photo's size; the plan is scaled to fit it


@cache
def stored(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@cache
def demo_map() -> SiteMap:
    """The approved layout from its file, so the pictures here do not need a database."""
    data = json.loads((LAYOUTS / f"{DEMO}.json").read_text(encoding="utf-8"))
    lanes = {n["id"]: [] for n in data["nodes"]}
    for lane in data["lanes"]:
        lanes[lane["from"]].append((lane["to"], lane["length"]))
    return SiteMap(
        data["entrance"],
        {n["id"]: (n["x"], n["y"]) for n in data["nodes"]},
        lanes,
        {b["id"]: {k: b[k] for k in ("zone", "node", "map")} for b in data["bays"]},
    )


@cache
def hero() -> dict:
    """One real check: the photo's outlines, and the same bays on the plan."""
    check, site, scene = stored("hero"), demo_map(), load_scene(DEMO)
    states = {b: (SAID[v["state"]], None) for b, v in check["bays"].items()}
    free = [b for b, (status, _) in states.items() if status == "available"]
    route = best_route(site, free)
    k = STAGE[1] / scene.view[3]
    dx = STAGE[0] / 2 - (scene.view[0] + scene.view[2] / 2) * k
    dy = -scene.view[1] * k

    def on_stage(point: tuple[float, float]) -> str:
        return f"{point[0] * k + dx:.1f},{point[1] * k + dy:.1f}"

    # Corners in the same order as in the photo: lane side first, so no shape turns inside out.
    bays = []
    for name, found in check["bays"].items():
        photo = found["outline"]
        plan = min(
            (_turned(scene.corners(name), n, flip) for n in range(4) for flip in (False, True)),
            key=lambda c, p=photo: _twist(p, c),
        )
        bays.append(
            {
                "id": name,
                "status": states[name][0],
                "photo": " ".join(f"{x},{y}" for x, y in photo),
                "plan": " ".join(on_stage(p) for p in plan),
            }
        )
    x, y = scene.centre(route.bay)
    return {
        "taken": check["taken"],
        "bays": bays,
        "drawing": draw(scene, site, states),
        "place": f"translate({dx:.2f} {dy:.2f}) scale({k:.4f})",
        "drive": f"{scene.road(route.path, route.bay)}L{x:g} {y:g}",
        "target": route.bay,
        "empty": len(free),
    }


def _turned(corners: list, by: int, flip: bool) -> list:
    line = corners[::-1] if flip else corners
    return line[by:] + line[:by]


def _twist(photo: list, plan: list) -> float:
    """Small when each side keeps its direction while the shape moves."""
    total = 0.0
    for i in range(4):
        a, b = photo[i], photo[(i + 1) % 4]
        c, d = plan[i], plan[(i + 1) % 4]
        one = math.atan2(b[1] - a[1], b[0] - a[0])
        two = math.atan2(d[1] - c[1], d[0] - c[0])
        total += 1 - math.cos(one - two)
    return total


def comparison(example: dict) -> dict:
    """Both drives of one stored trial, drawn on the plan."""
    site, scene = demo_map(), load_scene(DEMO)
    out = {}
    for arm in ("unguided", "guided"):
        bay, zone = example[arm]["bay"], example["preferred"]
        route = best_route(site, [bay])
        path = route.path
        if arm == "unguided" and site.bays[bay]["zone"] != zone:  # looked in the other zone first
            last = max(b for b, info in site.bays.items() if info["zone"] == zone)
            first = best_route(site, [last]).path
            path = first + best_route(site, [bay], start=first[-1]).path[1:]
        out[arm] = example[arm] | {"path": path, "line": scene.road(path, bay)}
    states = {b: ("available" if b in example["empty"] else "occupied", None) for b in site.bays}
    return out | {"drawing": draw(scene, site, states)}


def place_map(places: list[dict]) -> dict:
    """Real positions on a plain grid. One square is 2 km."""
    low_lat, low_lon, unit = 12.995, 77.530, 40  # 40 drawing units for 1 km
    east = 111.32 * math.cos(math.radians(13.05))
    shown = [
        p
        | {
            "x": round((p["lon"] - low_lon) * east * unit, 1),
            "y": round(480 - (p["lat"] - low_lat) * 110.57 * unit, 1),
        }
        for p in places
    ]
    return {"places": shown, "width": 400, "height": 480}


def register(app: Flask, web: SimpleNamespace) -> None:
    def sites() -> list:
        rows = database().execute("SELECT id FROM facility ORDER BY id = ? DESC, name", (DEMO,))
        return [web.current(r["id"]) for r in rows.fetchall()]

    def page(template: str, **values) -> str:
        db = database()
        return web.page(f"website/{template}.html", web.clock.now(db), labels=LABELS, **values)

    @app.get("/")
    def home() -> str:
        found = sites()
        first = found[0] if found else None
        return page(
            "home",
            sites=found,
            first=first,
            drawing=draw(load_scene(first.facility), first.site, first.bays)
            if first and first.site
            else None,
            checking=worker_alive(database(), web.now()),
            hero=hero(),
            study=stored("study"),
            stays=STAYS,
        )

    @app.get("/start")
    def start() -> Response:
        """The booking bar on the homepage. It only chooses the right page."""
        name = request.args.get("site", "")
        web.facility(name)
        where = "request_page" if request.args.get("when") == "later" else "phone"
        return redirect(url_for(where, name=name, stay=wanted_stay(STAY)))

    @app.get("/find")
    def find() -> str:
        words = (request.args.get("area") or "").strip()[:60]
        only_free = request.args.get("free") == "1"
        places = stored("places")["places"]
        low = words.casefold()
        near = [p for p in places if any(low in t.casefold() for t in (p["name"], *p["areas"]))]
        return page(
            "find",
            area=words,
            only_free=only_free,
            sites=[s for s in sites() if not only_free or s.site_status == "available"],
            places=[] if only_free else (near if words else places),
            nothing=bool(words) and not near,
            areas=sorted({a for p in places for a in p["areas"]}),
            chart=place_map(places),
        )

    @app.get("/how-it-works")
    def how() -> str:
        sunny = stored("sunny")
        wrong = sum(
            (b["truth"], b["said"]) == ("occupied", "vacant") for b in sunny["bays"].values()
        )
        return page(
            "how",
            hero=hero(),
            hero_check=stored("hero")["bays"],
            sunny=sunny,
            sunny_wrong={1: "one", 2: "two", 3: "three"}.get(wrong, wrong),
            study=stored("study"),
        )

    @app.get("/impact")
    def impact() -> str:
        study = stored("study")
        days = [date.fromisoformat(d["day"]) for d in study["days"]]
        return page(
            "impact",
            study=study,
            dates=[f"{d.day} {d:%B %Y}" for d in days],
            drives=[e | comparison(e) for e in study["examples"]],
        )

    @app.get("/help")
    def help() -> str:  # noqa: A001 - the address is /help
        return page("help", sites=sites())

    @app.get("/about")
    def about() -> str:
        return page("about")

    @app.get("/favicon.ico")
    def favicon() -> Response:
        raise ApiError(404, "not_found", "There is no icon at this address.")
