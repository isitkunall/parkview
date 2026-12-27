"""The one rule for what each bay shows and whether it may be offered (docs/states.md)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field

from .clock import in_period
from .route import SiteMap, load_map, reachable

GRACE_MS = 2 * 60_000
ORANGE_MS = 10 * 60_000

LABELS = {
    "closed": "Closed",
    "held": "Held",
    "overdue": "Overdue",
    "ending_soon": "Ending soon",
    "in_use": "In use",
    "no_data": "No data",
    "out_of_date": "Out of date",
    "waiting": "Waiting for new image",
    "uncertain": "Uncertain",
    "occupied": "Occupied",
    "available": "Available",
}
TAKEN = {"closed", "held", "overdue", "ending_soon", "in_use", "occupied"}


@dataclass(frozen=True)
class Facts:
    """Everything known about one bay. Each fact stays separate."""

    blocked: bool = False
    restricted: bool = False
    reachable: bool = True
    allocation: str | None = None  # held or active
    hold_expires_ms: int | None = None
    checked_in_ms: int | None = None
    departure_ms: int | None = None
    recheck_after_ms: int | None = None
    observation: str | None = None  # vacant, occupied, uncertain
    capture_ms: int | None = None
    valid_until_ms: int | None = None


def bay_status(f: Facts, now: int) -> tuple[str, str | None]:
    """Status and an optional note. The first matching row of the table wins."""
    fresh = f.capture_ms is not None and now < f.valid_until_ms
    recheck = f.recheck_after_ms
    if f.blocked or f.restricted:
        return "closed", None
    if f.allocation == "held":
        if now < f.hold_expires_ms:
            return "held", None
        # A hold that has ended counts as ended at once, even before clean-up runs.
        recheck = max(recheck or 0, f.hold_expires_ms)
    if f.allocation == "active":
        if not fresh or f.capture_ms <= f.checked_in_ms:
            note = "Not yet seen by camera"
        else:
            note = "Camera shows empty" if f.observation == "vacant" else None
        if now >= f.departure_ms:
            return "overdue", note
        return ("ending_soon" if now >= f.departure_ms - ORANGE_MS else "in_use"), note
    if f.capture_ms is None:
        return "no_data", None
    if not fresh:
        return "out_of_date", None
    if recheck is not None and f.capture_ms <= recheck:
        return "waiting", None
    if f.observation == "occupied":
        return "occupied", "Departure time unknown"
    if f.observation != "vacant":
        return "uncertain", None
    return ("available", None) if f.reachable else ("closed", None)


@dataclass(frozen=True)
class Snapshot:
    facility: str
    name: str
    site_status: str
    count: int | None
    zones: dict[str, int]
    bays: dict[str, tuple[str, str | None]]
    observed_ms: int | None
    valid_until_ms: int | None
    now: int
    last_attempt: str
    version: int
    interval_min: int
    site: SiteMap | None = field(default=None, repr=False)

    @property
    def offerable(self) -> list[str]:
        if self.site_status != "available":
            return []
        return [bay for bay, (status, _) in self.bays.items() if status == "available"]

    @property
    def valid_for_s(self) -> int:
        """Rounded down, so advice is never shown for too long."""
        if self.valid_until_ms is None:
            return 0
        return max(0, (self.valid_until_ms - self.now) // 1000)


def _site_status(is_open: bool, fresh: bool, statuses: list[str]) -> str:
    if not is_open:
        return "closed"
    if not fresh or not statuses:
        return "unknown"
    if "available" in statuses:
        return "available"
    return "full" if all(s in TAKEN for s in statuses) else "none_confirmed"


def plain_name(name: str) -> str:
    """The layout files add a remark for staff. Visitors read it beside the map instead."""
    return name.removesuffix(" (schematic)")


def snapshot(con: sqlite3.Connection, facility: str, now: int) -> Snapshot | None:
    """Current state of one site, or None if the site does not exist.

    Call inside a transaction when the answer decides a write.
    """
    site_row = con.execute(
        "SELECT f.*, b.capture_ms FROM facility f LEFT JOIN batch b ON b.id = f.current_batch "
        "WHERE f.id = ?",
        (facility,),
    ).fetchone()
    if site_row is None:
        return None
    capture = site_row["capture_ms"]
    valid = None if capture is None else capture + site_row["interval_min"] * 60_000 + GRACE_MS
    fresh = capture is not None and in_period(now, capture - 5_000, valid)
    site = load_map(con, site_row["current_layout"]) if site_row["current_layout"] else None
    can_reach = reachable(site) if site else set()
    rows = con.execute(
        "SELECT b.id, b.zone, b.kind, s.is_blocked, s.recheck_after_ms, o.state, a.status, "
        "a.hold_expires_ms, a.checked_in_ms, a.departure_ms "
        "FROM bay b JOIN bay_state s ON s.facility_id = b.facility_id AND s.bay_id = b.id "
        "JOIN bay_shape p ON p.facility_id = b.facility_id AND p.bay_id = b.id "
        "AND p.layout_id = :layout "
        "LEFT JOIN observation o ON o.batch_id = :batch AND o.bay_id = b.id "
        "LEFT JOIN allocation a ON a.facility_id = b.facility_id AND a.bay_id = b.id "
        "AND a.status IN ('held', 'active') WHERE b.facility_id = :facility ORDER BY b.id",
        {
            "facility": facility,
            "layout": site_row["current_layout"],
            "batch": site_row["current_batch"],
        },
    ).fetchall()
    bays, zones = {}, {}
    for r in rows:
        status, note = bay_status(
            Facts(
                blocked=bool(r["is_blocked"]),
                restricted=r["kind"] != "ordinary",
                reachable=r["id"] in can_reach,
                allocation=r["status"],
                hold_expires_ms=r["hold_expires_ms"],
                checked_in_ms=r["checked_in_ms"],
                departure_ms=r["departure_ms"],
                recheck_after_ms=r["recheck_after_ms"],
                observation=r["state"],
                capture_ms=capture,
                valid_until_ms=valid if fresh or capture is None else min(valid, now),
            ),
            now,
        )
        bays[r["id"]] = (status, note)
        zones[r["zone"]] = zones.get(r["zone"], 0) + (status == "available")
    state = _site_status(bool(site_row["is_open"]), fresh, [s for s, _ in bays.values()])
    last = con.execute(
        "SELECT status FROM batch WHERE facility_id = ? AND status <> 'running' "
        "ORDER BY id DESC LIMIT 1",
        (facility,),
    ).fetchone()
    known = state not in ("unknown", "closed")
    return Snapshot(
        facility=facility,
        name=plain_name(site_row["name"]),
        site_status=state,
        count=sum(zones.values()) if known else None,
        zones=zones if known else {},
        bays=bays,
        observed_ms=capture,
        valid_until_ms=valid,
        now=now,
        last_attempt="none" if last is None else ("failed" if last[0] == "failed" else "ok"),
        version=site_row["version"],
        interval_min=site_row["interval_min"],
        site=site,
    )


def camera_status(con: sqlite3.Connection, facility: str, now: int) -> str | None:
    """None if no camera is registered. Offline after two missed intervals."""
    row = con.execute(
        "SELECT MAX(d.last_seen_ms) AS seen, count(d.id) AS cameras, f.interval_min "
        "FROM facility f JOIN device d ON d.facility_id = f.id WHERE f.id = ?",
        (facility,),
    ).fetchone()
    if not row["cameras"]:
        return None
    if row["seen"] is None:
        return "never_seen"
    return "online" if now - row["seen"] < 2 * row["interval_min"] * 60_000 else "offline"
