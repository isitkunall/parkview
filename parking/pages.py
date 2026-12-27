"""Car park page, entrance display and QR code."""

from __future__ import annotations

import io
from dataclasses import replace
from types import SimpleNamespace

import segno
from flask import Flask, Response, request, url_for

from . import network
from .availability import LABELS
from .common import ApiError
from .network import phone_base
from .route import Route, SiteMap, best_route, zone_turn
from .scene import draw, load_scene

STAYS = (30, 60, 120, 240)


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


def wanted_stay(limits: tuple[int, int]) -> int:
    """The time already chosen on another page or in a refused form, so it is not lost."""
    text = request.form.get("stay_minutes") or request.args.get("stay") or ""
    value = int(text[:4]) if text.isascii() and text.isdecimal() else 60
    return value if limits[0] <= value <= limits[1] else 60


def register(app: Flask, web: SimpleNamespace) -> None:
    config = web.config

    @app.get("/f/<name>")
    def phone(name: str) -> str:
        return web.phone_page(name, None)

    def phone_page(name: str, problem: str | None) -> str:
        s = web.current(name)
        mine = web.visitor_view(name, s)
        booking = mine["booking"]
        nearest = best_route(s.site, s.offerable) if s.offerable else None
        route = to_zone(s.site, nearest)
        own = booking["bay_id"] if booking and booking["facility_id"] == name else None
        return web.page(
            "driver/facility.html",
            s.now,
            s=s,
            route=route,
            near=nearest.bay if nearest and not booking else "",  # a suggestion, D-019
            drawing=draw(load_scene(name), s.site, s.bays, None if own else route, own)
            if s.site
            else None,
            labels=LABELS,
            problem=problem,
            stays=STAYS,
            stay=wanted_stay(mine["limits"]),
            wanted=(request.args.get("bay") or "")[:8],
            **mine,
        )

    web.phone_page = phone_page

    @app.get("/f/<name>/sign")
    def sign(name: str) -> str:
        s = web.current(name)
        status = network.phone_status(config)
        return web.page(
            "entrance/sign.html",
            s.now,
            s=s,
            turns={z: zone_turn(s.site, z) for z in s.zones},
            phone=status,
            link=status.link + url_for("phone", name=name) if status.ok else None,
            drawing=draw(load_scene(name), s.site, s.bays) if s.site else None,
            labels=LABELS,
            theme="light" if request.args.get("theme") == "light" else "dark",
        )

    @app.get("/f/<name>/qr.<any(png, svg):kind>")
    def qr(name: str, kind: str) -> Response:
        """Made only from the settings file, never from the address in the request."""
        web.facility(name)
        base = phone_base(config.public_base_url)
        if base is None:
            raise ApiError(404, "not_found", "The phone link is not set up yet.")
        picture = io.BytesIO()
        code = segno.make(base + url_for("phone", name=name), error="m", micro=False)
        if kind == "png":
            code.save(picture, kind="png", scale=10, border=4)
            return Response(picture.getvalue(), mimetype="image/png")
        code.save(picture, kind="svg", scale=10, border=4, dark="#000", light="#fff")
        return Response(picture.getvalue(), mimetype="image/svg+xml")
