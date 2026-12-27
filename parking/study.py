"""Studies for tasks 061 to 063. Rules are fixed in docs/metrics.md, sections 2 to 5.

Run: python -m parking.study media layouts/demo-lot.json PREDICTIONS.csv OUTPUT_FOLDER
Nothing here is used by the running service.
"""

from __future__ import annotations

import csv
import json
import random
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from .route import SiteMap, best_route, distances

LIMITS = {5: 7, 10: 12}  # interval -> usable image age, minutes
LEVELS = (0.3, 0.6, 0.9, 1.0)
PER_LEVEL = 50
SEED = 62
CO2_PER_KM = 121.3  # g, ICCT India FY 2020-21, new cars on a test cycle
CO2_PER_LITRE = 2348  # g, US EPA, petrol


def site_from_file(path: Path) -> SiteMap:
    data = json.loads(path.read_text(encoding="utf-8"))
    nodes = {n["id"]: (n["x"], n["y"]) for n in data["nodes"]}
    lanes: dict[str, list] = {name: [] for name in nodes}
    for lane in data["lanes"]:
        if lane.get("open", True):
            lanes[lane["from"]].append((lane["to"], lane["length"]))
    bays = {b["id"]: {"zone": b["zone"], "node": b["node"], "map": b["map"]} for b in data["bays"]}
    return SiteMap(data["entrance"], nodes, lanes, dict(sorted(bays.items())))


# --- 061: five against ten minutes, with real labels at arrival ---


def grid(when: str) -> datetime:
    """Photos are taken a few seconds after each five-minute mark."""
    moment = datetime.fromisoformat(when)
    return moment.replace(minute=moment.minute - moment.minute % 5, second=0, microsecond=0)


def load_days(media: Path, predictions: Path | None = None) -> dict[str, dict[datetime, dict]]:
    """session -> time -> bay -> (truth, prediction or None)."""
    said = {}
    if predictions:
        with predictions.open(encoding="utf-8", newline="") as file:
            said = {(r["file"], r["bay"]): r["said"] for r in csv.DictReader(file)}
    with (media / "labels.csv").open(encoding="utf-8-sig", newline="") as file:
        labels = defaultdict(dict)
        for r in csv.DictReader(file):
            labels[r["file"]][r["bay"]] = (r["state"], said.get((r["file"], r["bay"])))
    days: dict[str, dict] = defaultdict(dict)
    with (media / "manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        for r in csv.DictReader(file):
            if r["kind"] == "photo" and (not predictions or r["set"] == "unseen"):
                days[r["session"]][grid(r["captured_at"])] = labels[r["file"]]
    return {name: dict(sorted(day.items())) for name, day in sorted(days.items())}


def turnover(days: dict) -> dict:
    """From labels only: how often a bay changes within 5 and 10 minutes."""
    result = {}
    for gap in (5, 10):
        moves = Counter()
        for day in days.values():
            for when, bays in day.items():
                later = day.get(when + timedelta(minutes=gap))
                for bay, (state, _) in bays.items() if later else ():
                    moves[state, later[bay][0]] += 1
        filled, freed = moves["vacant", "occupied"], moves["occupied", "vacant"]
        result[gap] = {
            "vacant_seen": filled + moves["vacant", "vacant"],
            "then_occupied": filled,
            "occupied_seen": freed + moves["occupied", "occupied"],
            "then_vacant": freed,
        }
    return result


def judge(at_capture: str, at_arrival: str) -> str:
    if at_capture == "occupied":
        return "detection_error" if at_arrival == "occupied" else "lucky"
    return "good" if at_arrival == "vacant" else "changed"


def arrivals(site: SiteMap, days: dict, interval: int) -> list[dict]:
    """One driver at every photo time, just before that photo could be published.

    So the age is always 5 minutes at the 5-minute interval, and 5 or 10 at the 10-minute one.
    """
    found = []
    for session, day in days.items():
        for when in list(day)[1:]:
            shot = when - timedelta(minutes=5)
            shot -= timedelta(minutes=shot.minute % interval)
            row = {"session": session, "arrival": when.isoformat(), "interval": interval}
            row |= {"image": shot.isoformat(), "bay": "", "outcome": "unknown"}
            truly = [b for b, (state, _) in day[when].items() if state == "vacant"]
            row |= {"vacant": len(truly), "vacant_offered": 0}
            if shot in day and when - shot <= timedelta(minutes=LIMITS[interval]):
                offered = [b for b, (_, said) in day[shot].items() if said == "vacant"]
                row["vacant_offered"] = len(set(truly) & set(offered))
                route = best_route(site, offered)
                if route:
                    row["bay"] = route.bay
                    row["outcome"] = judge(day[shot][route.bay][0], day[when][route.bay][0])
                else:
                    row["outcome"] = "missed" if truly else "rightly_none"
            found.append(row)
    return found


def share(top: int, bottom: int) -> float | None:
    return round(top / bottom, 4) if bottom else None


def summarise_arrivals(rows: list[dict]) -> dict:
    counts = Counter(r["outcome"] for r in rows)
    sent = sum(counts[k] for k in ("good", "changed", "detection_error", "lucky"))
    failed = counts["changed"] + counts["detection_error"]
    return {
        "arrivals": len(rows),
        "outcomes": dict(sorted(counts.items())),
        "sent_to_a_bay": sent,
        "found_it_taken": failed,
        "failure_rate": share(failed, sent),
        "changed_rate": share(counts["changed"], sent),
        "detection_rate": share(counts["detection_error"], sent),
        "vacant_bays_offered": share(
            sum(r["vacant_offered"] for r in rows), sum(r["vacant"] for r in rows)
        ),
    }


def failure_by_age(site: SiteMap, days: dict) -> dict:
    """Exact bay against its zone, for one image at three ages. Age 0 is detection error only.

    An exact bay fails if it is taken. A zone fails if none of its bays is vacant.
    """
    result = {}
    for age in (0, 5, 10):
        sent = bay_failed = zone_failed = 0
        for day in days.values():
            for shot, bays in day.items():
                now = day.get(shot + timedelta(minutes=age))
                route = best_route(site, [b for b, (_, said) in bays.items() if said == "vacant"])
                if not now or not route:
                    continue
                free = {b for b, (state, _) in now.items() if state == "vacant"}
                sent += 1
                bay_failed += route.bay not in free
                zone_failed += not any(site.bays[b]["zone"] == route.zone for b in free)
        result[age] = {"sent": sent, "bay_taken": bay_failed, "zone_full": zone_failed}
        result[age] |= {"bay_rate": share(bay_failed, sent), "zone_rate": share(zone_failed, sent)}
    return result


def between_batches(days: dict) -> dict | None:
    """A real case: vacant in the 10-minute image and seen correctly, taken 5 minutes later.

    The 5-minute interval already shows the car; the 10-minute one still offers the bay.
    """
    step = timedelta(minutes=5)
    for session, day in days.items():
        for when, bays in day.items():
            if when.minute % 10 or when + step not in day or when + 2 * step not in day:
                continue
            for bay, seen in bays.items():
                after, last = day[when + step][bay], day[when + 2 * step][bay]
                if (seen, after, last[0]) == (
                    ("vacant", "vacant"),
                    ("occupied", "occupied"),
                    "occupied",
                ):
                    return {"session": session, "bay": bay, "vacant_image": when.isoformat()}
    return None


# --- 062: paired trials ---


def drive(
    site: SiteMap, vacant: set[str], zones: list[str], target: str | None = None
) -> tuple[str, float]:
    """Drive the zones in order and take the first empty bay passed. Else drive to the exit.

    With a target, bays before the target are not considered.
    """
    metres, at = 0.0, site.entrance
    for zone in zones:
        stops = sorted(
            (distances(site, site.entrance)[info["node"]][0], bay)
            for bay, info in site.bays.items()
            if info["zone"] == zone
        )
        for _, bay in stops:
            if target and bay != target:
                continue
            target = None
            node = site.bays[bay]["node"]
            metres += distances(site, at)[node][0]
            at = node
            if bay in vacant:
                return bay, metres
    exits = [n for n, lanes in site.lanes.items() if not lanes]
    return "", metres + min(distances(site, at)[n][0] for n in exits)


def unguided(site: SiteMap, vacant: set[str], preferred: str) -> tuple[str, float]:
    zones = sorted({info["zone"] for info in site.bays.values()}, key=lambda z: z != preferred)
    return drive(site, vacant, zones)


def guided(
    site: SiteMap, said: dict[str, str], vacant: set[str], preferred: str
) -> tuple[str, float, str, str]:
    """Bay taken, metres, recommended bay, and what the sign showed."""
    route = best_route(site, [b for b, state in said.items() if state == "vacant"])
    if route:
        zones = sorted({info["zone"] for info in site.bays.values()}, key=lambda z: z != route.zone)
        return *drive(site, vacant, zones, route.bay), route.bay, "bay"
    if all(state == "occupied" for state in said.values()):
        return "", 0.0, "", "full"
    return *unguided(site, vacant, preferred), "", "unknown"


def pair(site: SiteMap, said: dict, vacant: set, preferred: str, info: dict) -> list[dict]:
    """The same scenario with and without guidance."""
    base = info | {"preferred": preferred, "vacant_at_arrival": len(vacant)}
    bay, metres = unguided(site, vacant, preferred)
    one = {"arm": "unguided", "recommended": "", "sign": "", "bay": bay, "metres": metres}
    one["outcome"] = "parked" if bay else "left"
    bay, metres, sent, sign = guided(site, said, vacant, preferred)
    two = {"arm": "guided", "recommended": sent, "sign": sign, "bay": bay, "metres": metres}
    two["outcome"] = "parked" if bay else ("did_not_enter" if sign == "full" else "left")
    for row in (one, two):
        row["rerouted"] = int(bool(row["recommended"]) and row["recommended"] not in vacant)
    return [base | one, base | two]


def simulate(site: SiteMap, seen: Counter, moves: dict) -> list[dict]:
    """200 made-up scenarios per interval. The same scenario is used at both intervals.

    Error rates come from task 060 and change rates from the labels. Errors are drawn
    independently, although real errors come in runs.
    """
    odds = {
        truth: [seen[truth, said] for said in ("vacant", "occupied", "uncertain")]
        for truth in ("vacant", "occupied")
    }
    flip = {
        "vacant": moves[5]["then_occupied"] / moves[5]["vacant_seen"],
        "occupied": moves[5]["then_vacant"] / moves[5]["occupied_seen"],
    }
    rows = []
    for level in LEVELS:
        for number in range(PER_LEVEL):
            seed = f"{SEED}-{level}-{number}"
            draw = random.Random(seed)  # noqa: S311 - a repeatable study, not a secret
            names = list(site.bays)
            full = set(draw.sample(names, round(level * len(names))))
            truth = {b: "occupied" if b in full else "vacant" for b in names}
            said = {
                b: draw.choices(("vacant", "occupied", "uncertain"), odds[truth[b]])[0]
                for b in names
            }
            moment, preferred = draw.random(), draw.choice("AB")
            change = {b: draw.random() for b in names}
            for interval in LIMITS:
                age = moment * interval
                vacant = {
                    b
                    for b in names
                    if (truth[b] == "vacant") != (change[b] < 1 - (1 - flip[truth[b]]) ** (age / 5))
                }
                info = {"trial": f"S{interval}-{level:.0%}-{number + 1:02d}", "seed": seed}
                info |= {"level": level, "interval": interval, "age_min": round(age, 2)}
                rows += pair(site, said, vacant, preferred, info)
    return rows


def replay_real(site: SiteMap, days: dict, interval: int) -> list[dict]:
    """The same comparison on real labels and real predictions of the unseen days."""
    rows = []
    for row in arrivals(site, days, interval):
        if row["outcome"] == "unknown":
            continue
        day, shot = days[row["session"]], datetime.fromisoformat(row["image"])
        now = day[datetime.fromisoformat(row["arrival"])]
        seed = f"{SEED}-{row['arrival']}"
        info = {"trial": f"R{interval}-{row['arrival'][:16]}", "seed": seed}
        info |= {"level": "", "interval": interval}
        info["age_min"] = (datetime.fromisoformat(row["arrival"]) - shot).seconds / 60
        vacant = {b for b, (state, _) in now.items() if state == "vacant"}
        said = {b: guess for b, (_, guess) in day[shot].items()}
        preferred = random.Random(seed).choice("AB")  # noqa: S311 - repeatable study
        rows += pair(site, said, vacant, preferred, info)
    return rows


def summarise_pairs(rows: list[dict]) -> dict:
    """Saving is unguided minus guided, in schematic metres. Negative means guidance was longer.

    Distances are compared only when both drivers parked. Other endings are counted.
    """
    pairs = list(zip(rows[::2], rows[1::2], strict=True))
    both = [(a, b) for a, b in pairs if a["bay"] and b["bay"]]
    saved = [a["metres"] - b["metres"] for a, b in both]
    sent = [b for _, b in pairs if b["recommended"]]
    failed = sum(b["rerouted"] for b in sent)
    result = {
        "trials": len(pairs),
        "both_parked": len(both),
        "endings": dict(
            sorted(Counter(f"{a['outcome']}/{b['outcome']}" for a, b in pairs).items())
        ),
        "sent_to_a_bay": len(sent),
        "found_it_taken": failed,
        "failure_rate": share(failed, len(sent)),
    }
    if saved:
        cuts = statistics.quantiles(saved, n=4, method="inclusive") if len(saved) > 1 else saved * 3
        base = sum(a["metres"] for a, _ in both)
        result["saving"] = {
            "median": statistics.median(saved),
            "mean": round(statistics.mean(saved), 2),
            "quartiles": [cuts[0], cuts[2]],
            "worst": min(saved),
            "best": max(saved),
            "share_longer": share(sum(s < 0 for s in saved), len(saved)),
            "share_same": share(sum(s == 0 for s in saved), len(saved)),
            "share_shorter": share(sum(s > 0 for s in saved), len(saved)),
            "mean_percent": round(100 * sum(saved) / base, 1) if base else None,
        }
    return result


# --- 063: environment ---


def moving_co2(metres_saved: float) -> float:
    """Grams. Only valid for real, measured metres."""
    return metres_saved / 1000 * CO2_PER_KM


def idling_co2(stopped_seconds_saved: float, litres_per_hour: float) -> float:
    """Grams. Only for time stopped with the engine on, never for moving time."""
    return stopped_seconds_saved / 3600 * litres_per_hour * CO2_PER_LITRE


# --- run ---


def save_rows(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main(arguments: list[str]) -> int:
    media, layout, predictions, out = (Path(a) for a in arguments)
    site = site_from_file(layout)
    days, everyday = load_days(media, predictions), load_days(media)
    moves = turnover(everyday)
    drivers = {n: arrivals(site, days, n) for n in LIMITS}
    save_rows(out / "061-arrivals.csv", [r for rows in drivers.values() for r in rows])
    delay = {
        "turnover_all_six_days": moves,
        "turnover_unseen_days": turnover(days),
        "intervals": {n: summarise_arrivals(rows) for n, rows in drivers.items()},
        "by_day": {
            n: {s: summarise_arrivals([r for r in rows if r["session"] == s]) for s in days}
            for n, rows in drivers.items()
        },
        "failure_by_image_age": failure_by_age(site, days),
        "example": between_batches(days),
    }
    seen = Counter(
        (truth, said) for day in days.values() for b in day.values() for truth, said in b.values()
    )
    made_up = simulate(site, seen, moves)
    real = [r for n in LIMITS for r in replay_real(site, days, n)]
    save_rows(out / "062-simulated.csv", made_up)
    save_rows(out / "062-real-days.csv", real)
    trials = {
        "simulated": {
            n: {
                f"{level:.0%}": summarise_pairs(
                    [r for r in made_up if (r["interval"], r["level"]) == (n, level)]
                )
                for level in LEVELS
            }
            | {
                "30-90%": summarise_pairs(
                    [r for r in made_up if r["interval"] == n and r["level"] < 1]
                )
            }
            for n in LIMITS
        },
        "real_days": {n: summarise_pairs([r for r in real if r["interval"] == n]) for n in LIMITS},
    }
    for name, data in (("061-delay", delay), ("062-trials", trials)):
        (out / f"{name}.json").write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"delay": delay, "trials": trials}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
