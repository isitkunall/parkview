"""Check recorded photos, clips and hand-made labels before anything is measured."""

from __future__ import annotations

import csv
import hashlib
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

from .clock import from_iso

SIZE = (1280, 720)
KINDS = {"photo": (".jpg", ".jpeg", ".png"), "clip": (".mp4", ".mov", ".avi")}
SETS = ("calibration", "unseen")
STATES = ("vacant", "occupied", "unclear")
FILE_COLUMNS = "file,sha256,kind,session,set,captured_at,source,permission,masked".split(",")
LABEL_COLUMNS = "file,bay,state,labelled_by".split(",")


@dataclass
class Report:
    problems: list[str] = field(default_factory=list)
    files: int = 0
    sessions: dict[str, set[str]] = field(default_factory=dict)
    states: dict[str, Counter] = field(default_factory=dict)


def file_hash(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _rows(path: Path, columns: list[str], problems: list[str]) -> list[dict[str, str]]:
    if not path.is_file():
        problems.append(f"{path.name} is missing.")
        return []
    try:
        with path.open(encoding="utf-8-sig", newline="") as file:
            reader = csv.DictReader(file)
            if reader.fieldnames != columns:
                problems.append(f"{path.name} needs these columns: {','.join(columns)}")
                return []
            return [{k: (r[k] or "").strip() for k in columns} for r in reader]
    except (UnicodeDecodeError, csv.Error):
        problems.append(f"{path.name} is not a readable UTF-8 CSV file.")
        return []


def _size(path: Path, kind: str) -> tuple[int, int] | None:
    """Width and height, or None if the file cannot be read."""
    if kind == "photo":
        # imdecode also works with folder names that OpenCV cannot open itself
        image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    else:
        video = cv2.VideoCapture(str(path))
        try:
            image = video.read()[1]
        finally:
            video.release()
    return None if image is None else (image.shape[1], image.shape[0])


def check_media(folder: Path, bays: list[str]) -> Report:
    """Look for every problem at once, so that one run gives the full list."""
    folder, report = Path(folder), Report()
    problems, seen, listed = report.problems, {}, {}
    rows = _rows(folder / "manifest.csv", FILE_COLUMNS, problems)
    if not rows and not problems:
        problems.append("manifest.csv lists no files.")

    root = folder.resolve()
    for row in rows:
        name, path = row["file"], folder / row["file"]
        if not name or not path.resolve().is_relative_to(root):
            problems.append(f"'{name}' is not a file inside this folder.")
            continue
        if name in listed:
            problems.append(f"{name}: listed twice.")
            continue
        listed[name] = row
        if row["kind"] not in KINDS or path.suffix.lower() not in KINDS[row["kind"]]:
            problems.append(f"{name}: 'kind' must be photo or clip and match the file type.")
            continue
        if row["set"] not in SETS or not row["session"]:
            problems.append(f"{name}: needs a session, and a set of calibration or unseen.")
        else:
            report.sessions.setdefault(row["session"], set()).add(row["set"])
        if not row["source"] or not row["permission"]:
            problems.append(f"{name}: source or permission is empty.")
        if row["masked"] not in ("yes", "not needed"):
            problems.append(f"{name}: 'masked' must be yes or not needed.")
        try:
            from_iso(row["captured_at"])
        except (ValueError, OverflowError):
            problems.append(f"{name}: captured_at must look like 2026-12-26T10:00:00+05:30")
        if not path.is_file():
            problems.append(f"{name}: file is missing.")
            continue
        report.files += 1
        found = file_hash(path)
        if found != row["sha256"].lower():
            problems.append(f"{name}: the file changed, or its sha256 is wrong.")
        if found in seen:
            problems.append(f"{name}: same content as {seen[found]}.")
        seen.setdefault(found, name)
        size = _size(path, row["kind"])
        if size is None:
            problems.append(f"{name}: cannot be opened.")
        elif size != SIZE:
            problems.append(f"{name}: is {size[0]} x {size[1]}, needs {SIZE[0]} x {SIZE[1]}.")

    for session, sets in report.sessions.items():
        if len(sets) > 1:
            problems.append(f"Session {session} is in both calibration and unseen.")

    known = {p for group in KINDS.values() for p in group}
    for path in sorted(folder.rglob("*")):
        name = path.relative_to(folder).as_posix()
        if path.suffix.lower() in known and name not in listed:
            problems.append(f"{name}: not listed in manifest.csv.")

    labelled = defaultdict(set)
    for row in _rows(folder / "labels.csv", LABEL_COLUMNS, problems):
        name, bay = row["file"], row["bay"]
        if name not in listed or bay not in bays or row["state"] not in STATES:
            problems.append(
                f"Label '{name} {bay} {row['state']}' has an unknown file, bay or state."
            )
        elif bay in labelled[name]:
            problems.append(f"{name}: {bay} is labelled twice.")
        elif not row["labelled_by"]:
            problems.append(f"{name}: {bay} does not say who labelled it.")
        else:
            labelled[name].add(bay)
            report.states.setdefault(listed[name]["set"], Counter())[row["state"]] += 1
    for name in listed:
        if missing := [b for b in bays if b not in labelled[name]]:
            problems.append(f"{name}: no label for {', '.join(missing)}.")
    for group in SETS:
        counts = report.states.get(group, Counter())
        for state in ("vacant", "occupied"):
            if rows and not counts[state]:
                problems.append(f"The {group} set has no {state} example.")
    return report
