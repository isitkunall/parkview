"""Calibrate the detector and measure it against labels. Formulas are in docs/metrics.md."""

from __future__ import annotations

import csv
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np

from .vision import Camera, Detector, Settings, quality, score, to_grey

TARGETS = {
    "vacant_precision": (0.95, "at least"),
    "wrongly_offered": (0.02, "at most"),
    "coverage": (0.85, "at least"),
    "vacant_found": (0.80, "at least"),
}


def load_set(media: Path, group: str) -> tuple[list[tuple[str, str]], dict[tuple[str, str], str]]:
    """Files with their session, and labels, for one set only."""
    with (media / "manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        files = [
            (r["file"], r["session"])
            for r in csv.DictReader(file)
            if r["set"] == group and r["kind"] == "photo"
        ]
    names = {name for name, _ in files}
    with (media / "labels.csv").open(encoding="utf-8-sig", newline="") as file:
        labels = {(r["file"], r["bay"]): r["state"] for r in csv.DictReader(file)}
    return sorted(files), {k: v for k, v in labels.items() if k[0] in names}


def read_image(path: Path) -> np.ndarray:
    image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"{path.name} cannot be opened.")
    return image


def calibrate(camera: Camera, media: Path, patches: dict[str, list[int]]) -> Settings:
    """Uses the calibration set only. Every rule here was fixed before the unseen set was used.

    - low: 5% below the lowest score of any occupied bay, so no known car is offered
    - high: the 1st percentile of occupied scores
    - picture limits: a margin below the worst usable calibration picture
    """
    files, labels = load_set(media, "calibration")
    rows, light, sharp, variation = [], [], [], []
    for name, _ in files:
        grey = to_grey(read_image(media / name))
        brightness, sharpness = quality(grey)
        light.append(brightness)
        sharp.append(sharpness)
        variation.extend(camera.flatness(grey).values())
        for bay, now in camera.features(grey).items():
            rows.append((bay, now, labels[name, bay]))
    moved = np.array(
        [np.subtract(now, camera.empty[bay]) for bay, now, state in rows if state == "occupied"]
    )
    edge, area = (float(v) for v in moved.mean(axis=0))
    scores = {
        state: [score(now, camera.empty[bay], edge, area) for bay, now, s in rows if s == state]
        for state in ("vacant", "occupied")
    }
    low = 0.95 * float(min(scores["occupied"]))
    return Settings(
        roi=camera.roi,
        edge_scale=round(edge, 5),
        contrast_scale=round(area, 5),
        low=round(low, 3),
        high=round(max(float(np.percentile(scores["occupied"], 1)), low + 0.05), 3),
        min_light=round(0.8 * min(light), 1),
        min_sharpness=round(0.5 * min(sharp), 1),
        min_variation=round(0.8 * min(variation), 2),
        patches=patches,
    )


def rates(counts: Counter) -> dict[str, float | None]:
    """The four measures. None means undefined, which never meets a target."""

    def share(top: int, bottom: int) -> float | None:
        return top / bottom if bottom else None

    vv, vo, vu = (counts["vacant", s] for s in ("vacant", "occupied", "uncertain"))
    ov, oo, ou = (counts["occupied", s] for s in ("vacant", "occupied", "uncertain"))
    return {
        "vacant_precision": share(vv, vv + ov),
        "wrongly_offered": share(ov, ov + oo + ou),
        "coverage": share(vv + vo + ov + oo, vv + vo + vu + ov + oo + ou),
        "vacant_found": share(vv, vv + vo + vu),
    }


def passes(values: dict[str, float | None]) -> bool:
    return all(
        values[name] is not None
        and (values[name] >= limit if way == "at least" else values[name] <= limit)
        for name, (limit, way) in TARGETS.items()
    )


def evaluate(detector: Detector, media: Path, group: str) -> dict:
    """A rejected picture counts as uncertain for all its bays, so it lowers coverage."""
    files, labels = load_set(media, group)
    total, sessions, rejected = Counter(), defaultdict(Counter), Counter()
    wrong, spent, unclear = [], [], 0
    for name, session in files:
        image = read_image(media / name)
        start = time.perf_counter()
        result = detector.analyse(image)
        spent.append((time.perf_counter() - start) * 1000)
        if result.reason:
            rejected[result.reason] += 1
        for bay in detector.camera.bays:
            truth = labels[name, bay]
            if truth == "unclear":
                unclear += 1
                continue
            said = result.bays[bay].state if result.bays else "uncertain"
            total[truth, said] += 1
            sessions[session][truth, said] += 1
            if truth == "occupied" and said == "vacant":
                wrong.append({"file": name, "bay": bay, "score": result.bays[bay].score})

    def table(counts: Counter) -> dict:
        return {f"{t}_seen_as_{s}": n for (t, s), n in sorted(counts.items())}

    values = rates(total)
    return {
        "set": group,
        "method": detector.settings.method,
        "roi": detector.camera.roi,
        "pictures": len(files),
        "rejected": dict(rejected),
        "unusable_labels": unclear,
        "counts": table(total),
        "rates": values,
        "targets_met": passes(values),
        "sessions": {k: {"counts": table(v), "rates": rates(v)} for k, v in sessions.items()},
        "false_offers": wrong,
        "ms_per_picture": {
            "median": round(float(np.median(spent)), 1),
            "p95": round(float(np.percentile(spent, 95)), 1),
        },
    }


def write_report(report: dict, path: Path) -> None:
    """Refuses to replace a report. The unseen set may be opened only once."""
    with path.open("x", encoding="utf-8", newline="\n") as file:
        json.dump(report, file, indent=1)
        file.write("\n")
