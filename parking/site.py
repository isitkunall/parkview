"""The public website: homepage, search, QR scan, how it works, technology, help and about."""

from __future__ import annotations

import json
import math
import re
from datetime import date
from functools import cache
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlsplit

from flask import Flask, Response, g, jsonify, redirect, request, url_for

from .availability import LABELS
from .bookings import AHEAD_MS, STAY
from .common import ApiError, database
from .operate import parse_time
from .pages import STAYS, wanted_stay
from .route import SiteMap, best_route
from .scene import draw, load_scene
from .worker import worker_alive

DATA = Path(__file__).parent / "data"
LAYOUTS = Path(__file__).parents[1] / "layouts"
MAIN = "b7-lot"
SAID = {"vacant": "available", "occupied": "occupied", "uncertain": "uncertain"}
LATE_MS = 30 * 60_000  # a search page may stay open for a while before it is sent


@cache
def stored(name: str) -> dict:
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@cache
def main_map() -> SiteMap:
    """The approved layout from its file, so the pictures here do not need a database."""
    data = json.loads((LAYOUTS / f"{MAIN}.json").read_text(encoding="utf-8"))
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
    """One real check, as outlines on its photo and as the drawn map."""
    check = stored("hero")
    states = {b: (SAID[v["state"]], None) for b, v in check["bays"].items()}
    return {
        "taken": check["taken"],
        "bays": check["bays"],
        "drawing": draw(load_scene(MAIN), main_map(), states),
        "empty": sum(status == "available" for status, _ in states.values()),
    }


def comparison(example: dict) -> dict:
    """Both drives of one stored trial, drawn on the plan."""
    site, scene = main_map(), load_scene(MAIN)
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
        rows = database().execute("SELECT id FROM facility ORDER BY id = ? DESC, name", (MAIN,))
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
            stays=STAYS,
        )

    @app.get("/start")
    def start() -> Response:
        """The search strip and Book Now. It only chooses the right page."""
        name = request.args.get("site") or MAIN
        web.facility(name)
        if not request.args.get("site"):
            return redirect(url_for("phone", name=name))
        g.page = find_page
        where, when = "phone", None
        if request.args.get("when") == "later":
            where = "request_page"
        elif day := request.args.get("date"):
            moment = parse_time(f"{day}T{request.args.get('time') or '00:00'}")
            now = web.clock.now(database())
            if not now - LATE_MS <= moment <= now + AHEAD_MS[1]:
                raise ApiError(400, "invalid_input", "Choose a time within the next 24 hours.")
            if moment >= now + AHEAD_MS[0]:
                where, when = "request_page", f"{day}T{request.args.get('time')}"[:16]
        return redirect(url_for(where, name=name, stay=wanted_stay(STAY), when=when))

    # ---- entrance QR -----------------------------------------------------

    def read_entrance(text: str) -> str:
        """The car park in a scanned or typed text. Only our own entrance codes are accepted."""
        text = text.strip()
        try:
            link = urlsplit(text[:200]) if re.match(r"https?://", text, re.I) else None
        except ValueError:
            raise ApiError(422, "not_ours", "This is not a BaySense code.") from None
        if link:
            if (link.hostname or "") not in web.config.allowed_hosts:
                raise ApiError(422, "not_ours", "This is not a BaySense code.")
            if link.path.startswith("/pass/"):
                raise ApiError(422, "is_pass", "This is a parking pass. Scan the entrance sign.")
            text = m.group(1) if (m := re.fullmatch(r"/f/([^/]+)/?", link.path)) else ""
        name = re.sub(r"\s+", "-", text).lower()
        found = (
            re.fullmatch(r"[a-z0-9-]{1,40}", name)
            and database().execute("SELECT id FROM facility WHERE id = ?", (name,)).fetchone()
        )
        if not found:
            raise ApiError(404, "not_found", "No car park has this code.")
        return found["id"]

    def scan_page(problem: str | None) -> str:
        return page("scan", problem=problem, typed=(request.args.get("code") or "")[:60])

    @app.get("/scan")
    def scan() -> Response | str:
        if not (code := (request.args.get("code") or "").strip()):
            return scan_page(None)
        g.page = scan_page
        return redirect(url_for("phone", name=read_entrance(code)))

    @app.get("/api/scan")
    def api_scan() -> Response:
        name = read_entrance(request.args.get("code") or "")
        return jsonify(
            facility=name, name=web.facility(name)["name"], open=url_for("phone", name=name)
        )

    @app.get("/find")
    def find() -> str:
        return find_page(None)

    def find_page(problem: str | None) -> str:
        words = (request.args.get("area") or "").strip()[:60]
        only_free = request.args.get("free") == "1"
        places = stored("places")["places"]
        low = words.casefold()
        near = [p for p in places if any(low in t.casefold() for t in (p["name"], *p["areas"]))]
        return page(
            "find",
            problem=problem,
            stays=STAYS,
            all_sites=sites(),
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
        return page("how")

    @app.get("/technology")
    def technology() -> str:
        study, sunny = stored("study"), stored("sunny")
        days = [date.fromisoformat(d["day"]) for d in study["days"]]
        wrong = sum(
            (b["truth"], b["said"]) == ("occupied", "vacant") for b in sunny["bays"].values()
        )
        return page(
            "technology",
            hero=hero(),
            sunny=sunny,
            sunny_wrong={1: "one", 2: "two", 3: "three"}.get(wrong, wrong),
            study=study,
            dates=[f"{d.day} {d:%B %Y}" for d in days],
            drives=[e | comparison(e) for e in study["examples"]],
        )

    @app.get("/impact")
    def impact() -> Response:
        """The old address of these results."""
        return redirect(url_for("technology", _anchor="impact"))

    @app.get("/help")
    def help() -> str:  # noqa: A001 - the address is /help
        return page("help", sites=sites())

    @app.get("/about")
    def about() -> str:
        return page("about")

    @app.get("/favicon.ico")
    def favicon() -> Response:
        raise ApiError(404, "not_found", "There is no icon at this address.")
