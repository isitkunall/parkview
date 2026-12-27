"""Import one camera of the PKLot dataset as test media (decision D-011).

The rule for choosing days is fixed here, before any detection result exists.
PKLot: P. Almeida et al., Expert Systems with Applications, 2015. Licence CC BY 4.0.
"""

from __future__ import annotations

import csv
import json
import re
import tarfile
import zlib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree  # noqa: S405 - entities are refused below
from zoneinfo import ZoneInfo

from .media import FILE_COLUMNS, LABEL_COLUMNS, file_hash

MEMBER = re.compile(
    r"PKLot/PKLot/UFPR05/(Sunny|Cloudy|Rainy)/(\d{4}-\d\d-\d\d)/(\2_\d\d_\d\d_\d\d)\.(jpg|xml)"
)
SPACES = {str(n): f"A0{n}" for n in range(1, 6)} | {str(n + 10): f"B0{n}" for n in range(1, 6)}
ZONE = ZoneInfo("America/Sao_Paulo")
MAX_FILE = 5_000_000
MIN_FRAMES, MIN_EACH_STATE, MAX_SHIFT_PX = 20, 30, 8

Outline = list[tuple[int, int]]


class ImportProblem(Exception):
    """The dataset cannot be used as it is."""


@dataclass(frozen=True)
class Frame:
    weather: str
    day: str
    stamp: str
    states: dict[str, str]
    outlines: dict[str, Outline]


def read_labels(data: bytes) -> tuple[dict[str, str], dict[str, Outline]] | None:
    """States and outlines of our ten bays, or None if any of them is missing."""
    if b"<!" in data:
        return None  # no document types or entities
    try:
        root = ElementTree.fromstring(data)  # noqa: S314
        states, outlines = {}, {}
        for space in root.iter("space"):
            bay, occupied = SPACES.get(space.get("id", "")), space.get("occupied")
            points = [(int(p.get("x")), int(p.get("y"))) for p in space.iterfind("contour/*")]
            if bay and occupied in ("0", "1") and len(points) == 4:
                states[bay] = "occupied" if occupied == "1" else "vacant"
                outlines[bay] = points
    except (ElementTree.ParseError, TypeError, ValueError):
        return None
    return (states, outlines) if len(states) == len(SPACES) else None


def unpack(archive: Path, folder: Path) -> list[Frame]:
    """Copy only this camera's files, under names we build ourselves."""
    folder.mkdir(parents=True, exist_ok=True)
    labels: dict[tuple[str, str, str], bytes] = {}
    images: set[tuple[str, str, str]] = set()
    try:
        with tarfile.open(archive, "r|gz") as tar:
            for member in tar:
                match = MEMBER.fullmatch(member.name)
                if not match or not member.isfile() or member.size > MAX_FILE:
                    continue
                weather, day, stamp, kind = match.groups()
                data = tar.extractfile(member).read()
                if kind == "xml":
                    labels[weather, day, stamp] = data
                else:
                    (folder / f"{stamp}.jpg").write_bytes(data)
                    images.add((weather, day, stamp))
    except (tarfile.TarError, EOFError, zlib.error) as error:
        raise ImportProblem("The archive is incomplete or damaged. Download it again.") from error
    frames = []
    for key in sorted(images & labels.keys()):
        if found := read_labels(labels[key]):
            frames.append(Frame(*key, *found))
    return frames


def shift(one: dict[str, Outline], two: dict[str, Outline]) -> float:
    """Largest movement of any corner, in pixels."""
    return max(
        ((x1 - x2) ** 2 + (y1 - y2) ** 2) ** 0.5
        for bay in one
        for (x1, y1), (x2, y2) in zip(one[bay], two[bay], strict=True)
    )


def choose_days(frames: list[Frame]) -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Pick whole dates, so one date is never on both sides.

    A date counts as Rainy with at least 20 rainy photos, and as Sunny or Cloudy only when
    all its photos are. A usable date has enough photos, enough of both states, and bay
    outlines that match the most common ones. For each type, the first usable date is for
    calibration and the last is unseen.
    """
    days: dict[str, list[Frame]] = defaultdict(list)
    for frame in frames:
        days[frame.day].append(frame)
    common = Counter(json.dumps(f.outlines, sort_keys=True) for f in frames)
    if not common:
        raise ImportProblem("No complete labels were found.")
    reference = json.loads(common.most_common(1)[0][0])

    usable, notes = defaultdict(list), []
    for day, group in sorted(days.items()):
        weather = Counter(f.weather for f in group)
        states = Counter(s for f in group for s in f.states.values())
        moved = max(shift(reference, f.outlines) for f in group)
        if weather["Rainy"] >= MIN_FRAMES:
            kind = "Rainy"
        else:
            kind = next(iter(weather)) if len(weather) == 1 else "Mixed"
        reasons = []
        if kind == "Mixed":
            reasons.append("mixed weather without enough rain")
        if len(group) < MIN_FRAMES:
            reasons.append("few frames")
        if min(states["vacant"], states["occupied"]) < MIN_EACH_STATE:
            reasons.append("one state is rare")
        if moved > MAX_SHIFT_PX:
            reasons.append("camera moved")
        notes.append(
            f"{day} {kind}: {dict(weather)}, {states['vacant']} vacant, "
            f"{states['occupied']} occupied, moved {moved:.0f} px, {', '.join(reasons) or 'usable'}"
        )
        if not reasons:
            usable[kind].append(day)

    chosen = {}
    for kind in ("Sunny", "Cloudy", "Rainy"):
        if len(usable[kind]) < 2:
            raise ImportProblem(f"Fewer than two usable {kind} days.\n" + "\n".join(notes))
        chosen[usable[kind][0]] = (kind, "calibration")
        chosen[usable[kind][-1]] = (kind, "unseen")
    return chosen, notes


def import_pklot(archive: Path, work: Path, media: Path) -> list[str]:
    if media.exists() and any(media.iterdir()):
        raise ImportProblem(f"{media.name} is not empty. Nothing was changed.")
    frames = unpack(archive, work)
    chosen, notes = choose_days(frames)
    media.mkdir(parents=True, exist_ok=True)
    selected = [f for f in frames if f.day in chosen]
    with (
        (media / "manifest.csv").open("w", encoding="utf-8", newline="") as files,
        (media / "labels.csv").open("w", encoding="utf-8", newline="") as labels,
    ):
        file_rows, label_rows = csv.writer(files), csv.writer(labels)
        file_rows.writerow(FILE_COLUMNS)
        label_rows.writerow(LABEL_COLUMNS)
        for frame in selected:
            name = f"{chosen[frame.day][1]}/{frame.stamp}.jpg"
            (media / name).parent.mkdir(exist_ok=True)
            (media / name).write_bytes((work / f"{frame.stamp}.jpg").read_bytes())
            taken = datetime.strptime(frame.stamp, "%Y-%m-%d_%H_%M_%S").replace(tzinfo=ZONE)
            file_rows.writerow(
                [
                    name,
                    file_hash(media / name),
                    "photo",
                    f"ufpr05-{chosen[frame.day][0].lower()}-{frame.day}",
                    chosen[frame.day][1],
                    taken.isoformat(),
                    f"PKLot UFPR05 {frame.weather}",
                    "CC BY 4.0, Almeida et al. 2015",
                    "not needed",
                ]
            )
            for bay, state in sorted(frame.states.items()):
                label_rows.writerow([name, bay, state, "PKLot authors"])
    first = next(f for f in selected if chosen[f.day][1] == "calibration")
    (media / "outlines.json").write_text(
        json.dumps({"from": first.stamp, "bays": first.outlines}, indent=1), encoding="utf-8"
    )
    return notes + [f"{group}: {kind} {day}" for day, (kind, group) in chosen.items()]
