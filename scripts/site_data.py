"""Makes the facts and photos that the website shows, from stored evidence. Nothing is typed by hand.

python scripts/site_data.py        writes parking/data/*.json and parking/static/img/*.jpg
tests/test_website.py runs the same functions and compares the result with the files.
"""

import csv
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))

import cv2  # noqa: E402

from parking.layout import check_reference, read_layout  # noqa: E402
from parking.vision import Camera, Detector, Settings  # noqa: E402

DATA, IMAGES = ROOT / "parking/data", ROOT / "parking/static/img"
EVIDENCE = ROOT / "evidence/data"
REFERENCE = "calibration/2013-03-09_07_30_01.jpg"
HERO = "calibration/2013-03-05_07_10_01.jpg"
SUNNY = "unseen/2013-04-15_07_45_02.jpg"


def detector() -> tuple[Detector, dict]:
    layout = read_layout(ROOT / "layouts/demo-lot.json", "demo-lot")
    photo = check_reference(layout, (ROOT / "media" / REFERENCE).read_bytes())
    settings = Settings.load(ROOT / "layouts/demo-lot.vision.json")
    return Detector(Camera(layout, photo, settings.patches), settings), layout


def look(photo: Path) -> dict:
    """The frozen detector's answer for one photo."""
    found, layout = detector()
    result = found.analyse(cv2.imread(str(photo)))
    return {
        b["id"]: {
            "state": result.bays[b["id"]].state,
            "score": round(result.bays[b["id"]].score, 3),
            "outline": b["polygon"],
        }
        for b in layout["bays"]
    }


def told(photo: str) -> dict:
    """What the saved unseen test said about one photo, and what was really there."""
    with (EVIDENCE / "060-predictions.csv").open(encoding="utf-8-sig", newline="") as file:
        return {
            r["bay"]: {"truth": r["truth"], "said": r["said"]}
            for r in csv.DictReader(file)
            if r["file"] == photo
        }


def example(trial: str, title: str, note: str) -> dict:
    """Both drives of one simulated visit, as they were stored."""
    with (EVIDENCE / "062-simulated.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = {r["arm"]: r for r in csv.DictReader(file) if r["trial"] == trial}
    arms = {a: {"bay": r["bay"], "metres": float(r["metres"])} for a, r in rows.items()}
    return {
        "trial": trial, "title": title, "note": note, "preferred": rows["guided"]["preferred"],
        "empty": sorted({r["bay"] for r in rows.values()}),
    } | arms  # fmt: skip


def study() -> dict:
    def load(name: str) -> dict:
        return json.loads((EVIDENCE / name).read_text(encoding="utf-8"))

    seen, delay, trials = load("060-unseen.json"), load("061-delay.json"), load("062-trials.json")
    simulated = trials["simulated"]["5"]
    return {
        "photos": seen["pictures"],
        "observations": sum(seen["counts"].values()),
        "precision": round(100 * seen["rates"]["vacant_precision"], 1),
        "wrong_offers": seen["counts"]["occupied_seen_as_vacant"],
        "occupied": sum(v for k, v in seen["counts"].items() if k.startswith("occupied")),
        "coverage": round(100 * seen["rates"]["coverage"], 1),
        "found": round(100 * seen["rates"]["vacant_found"], 1),
        "days": [
            {
                "day": name[-10:],
                "weather": name.split("-")[1],
                "precision": round(100 * s["rates"]["vacant_precision"], 1),
            }
            for name, s in seen["sessions"].items()
        ],
        "exact_taken": {
            k: round(100 * v["bay_rate"], 1) for k, v in delay["failure_by_image_age"].items()
        },
        "zone_full": {
            k: round(100 * v["zone_rate"], 1) for k, v in delay["failure_by_image_age"].items()
        },
        "saving": {
            level: {
                "median": s["saving"]["median"],
                "mean": s["saving"]["mean"],
                "worst": s["saving"]["worst"],
                "best": s["saving"]["best"],
                "shorter": round(100 * s["saving"]["share_shorter"]),
                "same": round(100 * s["saving"]["share_same"]),
                "longer": round(100 * s["saving"]["share_longer"]),
                "trials": s["both_parked"],
            }
            for level, s in simulated.items()
            if level in ("30%", "60%", "90%", "30-90%")
        },
        "examples": [
            example(
                "S5-90%-06",
                "A better visit",
                "One bay is empty, on the right. Without the map the driver tries the left side first and must go around.",
            ),
            example(
                "S5-90%-04",
                "A usual visit",
                "Both drivers reach the same bay on the same way. This was the most common result.",
            ),
        ],
        "real_days": {
            "median": trials["real_days"]["5"]["saving"]["median"],
            "mean": trials["real_days"]["5"]["saving"]["mean"],
            "trials": trials["real_days"]["5"]["both_parked"],
        },
    }


def main() -> None:
    DATA.mkdir(exist_ok=True)
    IMAGES.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "media" / HERO, IMAGES / "hero.jpg")
    shutil.copy2(ROOT / "media" / SUNNY, IMAGES / "sunny.jpg")
    found, layout = (
        look(ROOT / "media" / HERO),
        read_layout(ROOT / "layouts/demo-lot.json", "demo-lot"),
    )
    outline = {b["id"]: b["polygon"] for b in layout["bays"]}
    sunny = {k: v | {"outline": outline[k]} for k, v in told(SUNNY).items()}
    for name, value in (
        ("hero", {"file": HERO, "taken": "5 March 2013, 07:10", "bays": found}),
        ("sunny", {"file": SUNNY, "taken": "15 April 2013, 07:45", "bays": sunny}),
        ("study", study()),
    ):
        text = json.dumps(value, indent=1)
        (DATA / f"{name}.json").write_text(text + "\n", encoding="utf-8", newline="\n")
        print(f"{name}: {len(text)} characters")


if __name__ == "__main__":
    main()
