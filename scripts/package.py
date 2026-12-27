"""Makes one folder and one zip that can be installed on another Windows laptop.

Run from the project folder: python scripts/package.py OUTPUT_FOLDER [--wheels]
Only listed files go in. Settings, databases, own footage and unseen days never do.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

from make_clip import make_clip

ROOT = Path(__file__).parents[1]
FOLDERS = ("parking", "layouts", "scripts", "tests", "docs", "firmware", "evidence", "control")
FILES = ("README.md", "requirements.txt", "requirements-dev.txt", "config.example.toml")
FILES += ("pyproject.toml", ".gitignore", "CLAUDE.md")
REFERENCE = "calibration/2013-03-09_07_30_01.jpg"
RELEASE = "3.0"
CODE = ("parking", "layouts", "scripts", "tests", "firmware")
PRIVATE = re.compile(rb"[A-Za-z]:\\\\?Users\\\\?\w+", re.I)
TEXT = {".py", ".md", ".csv", ".json", ".toml", ".txt", ".html", ".js", ".css", ".ps1", ".sql"}


def candidate() -> str:
    """Identifies the program: the same code always gives the same ID."""
    total = hashlib.sha256()
    names = [p for f in CODE for p in (ROOT / f).rglob("*") if p.is_file()]
    names += [ROOT / f for f in FILES if f.startswith("requirements")]
    for path in sorted(names):
        if "__pycache__" not in path.parts:
            total.update(path.relative_to(ROOT).as_posix().encode() + b"\0")
            total.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    return total.hexdigest()[:12]


def demo_photos(out: Path) -> int:
    """Only the public PKLot photos that the replay shows, with their source."""
    plan = json.loads((ROOT / "layouts/demo-lot.replay.json").read_text(encoding="utf-8"))
    wanted = {REFERENCE, *(s["file"] for s in plan["steps"])}
    with (ROOT / "media/manifest.csv").open(encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)
        rows = [r for r in reader if r["file"] in wanted]
    if {r["file"] for r in rows} != wanted or any(
        r["set"] == "unseen" or "PKLot" not in r["source"] for r in rows
    ):
        raise SystemExit("The replay photos are not all public calibration photos.")
    (out / "media/calibration").mkdir(parents=True)
    for row in rows:
        shutil.copy2(ROOT / "media" / row["file"], out / "media" / row["file"])
    with (out / "media/manifest.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, reader.fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    make_clip(out / "media" / plan["steps"][0]["file"], out / "media/demo-clip.mp4")
    return len(rows)


def main(place: Path, wheels: bool) -> int:
    name = f"b7-parking-{candidate()}"
    out = place / name
    if out.exists():
        raise SystemExit(f"{out} already exists.")
    out.mkdir(parents=True)
    skip = shutil.ignore_patterns("__pycache__", "*.pyc", "secrets.h", "*.db*")
    for folder in FOLDERS:
        shutil.copytree(ROOT / folder, out / folder, ignore=skip)
    for file in FILES:
        shutil.copy2(ROOT / file, out / file)
    photos = demo_photos(out)
    if wheels:
        subprocess.run(  # noqa: S603 - fixed command
            [sys.executable, "-m", "pip", "download", "-q", "--disable-pip-version-check"]
            + ["--no-deps", "--only-binary", ":all:", "-d", str(out / "wheels")]
            + ["-r", str(ROOT / "requirements.txt")],
            check=True,
        )
    found = [
        p.relative_to(out).as_posix()
        for p in out.rglob("*")
        if p.suffix in TEXT and PRIVATE.search(p.read_bytes())
    ]
    if found or (out / "config.toml").exists() or (out / "data").exists():
        shutil.rmtree(out)
        raise SystemExit(f"Stopped. A personal folder name is written in: {found}")
    files = {
        p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(out.rglob("*"))
        if p.is_file()
    }
    (out / "VERSION.json").write_text(
        json.dumps({"release": RELEASE, "candidate": candidate(), "files": files}, indent=1), encoding="utf-8"
    )
    pack = shutil.make_archive(str(out), "zip", place, name)
    size = Path(pack).stat().st_size / 1e6
    print(f"{name}: {len(files)} files, {photos} photos, zip {size:.1f} MB")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--id"]:
        print(candidate())
    else:
        sys.exit(main(Path(sys.argv[1]).resolve(), "--wheels" in sys.argv))
