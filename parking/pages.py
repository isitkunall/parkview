"""Public pages: car park list, entrance sign, phone page and QR code."""

from __future__ import annotations

import io
import ipaddress
from dataclasses import replace
from types import SimpleNamespace
from urllib.parse import urlsplit

import segno
from flask import Flask, Response, request, url_for

from .availability import LABELS, Snapshot
from .common import ApiError, database
from .route import Route, SiteMap, best_route, zone_turn
from .worker import worker_alive


def phone_base(url: str) -> str | None:
    """The address phones can use, or None if it only works on this laptop."""
    host = urlsplit(url).hostname if url else None
    if not host or host == "localhost" or host.endswith(".localhost"):
        return None
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return url
    return None if address.is_loopback or address.is_unspecified else url


def draw_map(site: SiteMap, bays: dict, route: Route | None) -> dict:
    """Shapes for the drawing. The y axis is turned over, because screens count downwards."""
    xs = [x for x, _ in site.nodes.values()]
    ys = [y for _, y in site.nodes.values()]
    for info in site.bays.values():
        x, y, w, h = info["map"]
        xs += [x, x + w]
        ys += [y, y + h]
    left, top = min(xs) - 1, max(ys) + 1

    def at(point: tuple[float, float]) -> tuple[float, float]:
        return round(point[0] - left, 2), round(top - point[1], 2)

    lanes = [
        (*at(site.nodes[a]), *at(site.nodes[b])) for a, out in site.lanes.items() for b, _ in out
    ]
    shapes = []
    for name, info in site.bays.items():
        x, y, w, h = info["map"]
        corner = at((x, y + h))
        shapes.append(
            {
                "id": name,
                "x": corner[0],
                "y": corner[1],
                "w": w,
                "h": h,
                "status": bays[name][0],
                "chosen": route is not None and route.bay == name,
            }
        )
    return {
        "width": round(max(xs) - min(xs) + 2, 2),
        "height": round(max(ys) - min(ys) + 2, 2),
        "lanes": lanes,
        "bays": shapes,
        "entrance": at(site.nodes[site.entrance]),
        "route": " ".join(f"{x},{y}" for x, y in (at(p) for p in route.points)) if route else "",
    }


def to_zone(site: SiteMap, route: Route | None) -> Route | None:
    """Guidance without a hold names only the zone, decision D-013.

    The path stops where the zone begins, so the map never points at one bay.
    """
    if route is None:
        return None
    inside = {info["node"] for info in site.bays.values() if info["zone"] == route.zone}
    end = next(i for i, node in enumerate(route.path) if node in inside) + 1
    steps = [route.steps[0], "Take the first empty bay you pass."]
    return replace(
        route, bay="", metres=0.0, path=route.path[:end], points=route.points[:end], steps=steps
    )


def register(app: Flask, web: SimpleNamespace) -> None:
    config = web.config

    @app.get("/")
    def home() -> str:
        db = database()
        now = web.clock.now(db)
        sites = [web.current(r["id"]) for r in db.execute("SELECT id FROM facility ORDER BY name")]
        return web.page(
            "home.html", now, sites=sites, checking=worker_alive(db, web.now()), labels=LABELS
        )

    @app.get("/f/<name>")
    def phone(name: str) -> str:
        return web.phone_page(name, None)

    def phone_page(name: str, problem: str | None) -> str:
        s = web.current(name)
        route = to_zone(s.site, best_route(s.site, s.offerable)) if s.offerable else None
        return web.page(
            "phone.html",
            s.now,
            s=s,
            route=route,
            drawing=draw_map(s.site, s.bays, route) if s.site else None,
            labels=LABELS,
            problem=problem,
            **web.visitor_view(name, s),
        )

    web.phone_page = phone_page

    @app.get("/f/<name>/sign")
    def sign(name: str) -> str:
        s = web.current(name)
        base = phone_base(config.public_base_url)
        return web.page(
            "sign.html",
            s.now,
            s=s,
            turns={z: zone_turn(s.site, z) for z in s.zones},
            link=base + url_for("phone", name=name) if base else None,
            theme="dark" if request.args.get("theme") == "dark" else "light",
        )

    @app.get("/f/<name>/qr.png")
    def qr(name: str) -> Response:
        """Made only from the settings file, never from the address in the request."""
        web.facility(name)
        base = phone_base(config.public_base_url)
        if base is None:
            raise ApiError(404, "not_found", "The phone link is not set up yet.")
        picture = io.BytesIO()
        segno.make(base + url_for("phone", name=name), error="m", micro=False).save(
            picture, kind="png", scale=10, border=4
        )
        return Response(picture.getvalue(), mimetype="image/png")


def age_minutes(s: Snapshot) -> int:
    return max(0, s.now - s.observed_ms) // 60_000
