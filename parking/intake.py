"""Accept one photo or clip into the private media folder, or refuse it with a clear code.

Accepting media never changes availability. Only a published batch can do that.
"""

from __future__ import annotations

import hashlib
import os
import secrets
import sqlite3
from pathlib import Path
from typing import BinaryIO

import cv2
import numpy as np

from .db import write_tx

LIMITS = {"still": 10 * 1024 * 1024, "clip": 200 * 1024 * 1024}
FUTURE_MS = 5_000
CHUNK = 1024 * 1024
MESSAGES = {
    "not_found": "We could not find this car park, or it has no camera layout.",
    "too_large": "The file is too large.",
    "unsupported_media": "Use a JPEG or PNG photo, or an MP4, MOV or AVI clip.",
    "bad_image": "The file is damaged or has the wrong picture size.",
    "bad_time": "The capture time is missing or in the future.",
    "duplicate": "This file was already added.",
}


class IntakeError(Exception):
    def __init__(self, code: str, media_id: int | None = None) -> None:
        super().__init__(MESSAGES[code])
        self.code, self.media_id = code, media_id


def file_type(head: bytes, kind: str) -> str | None:
    """File ending chosen from the content. The sender's file name is never used."""
    if kind == "still":
        if head.startswith(b"\xff\xd8\xff"):
            return ".jpg"
        return ".png" if head.startswith(b"\x89PNG\r\n\x1a\n") else None
    if head[4:8] == b"ftyp":
        return ".mp4"
    return ".avi" if head[:4] == b"RIFF" and head[8:12] == b"AVI " else None


def stated_size(data: bytes) -> tuple[int, int] | None:
    """Width and height from the header, so a huge picture is refused before decoding."""
    if data.startswith(b"\x89PNG"):
        if data[12:16] != b"IHDR":
            return None
        return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
    at = 2
    while at + 9 <= len(data) and data[at] == 0xFF:
        marker = data[at + 1]
        if marker == 0xFF:  # padding
            at += 1
            continue
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            height, width = data[at + 5 : at + 7], data[at + 7 : at + 9]
            return int.from_bytes(width, "big"), int.from_bytes(height, "big")
        at += 2 + int.from_bytes(data[at + 2 : at + 4], "big")
    return None


def _readable(path: Path, kind: str, size: tuple[int, int]) -> bool:
    if kind == "still":
        data = path.read_bytes()
        if stated_size(data) not in (size, size[::-1]):  # a phone may store it turned
            return False
        try:
            image = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        except cv2.error:
            return False
    else:
        video = cv2.VideoCapture(str(path))
        try:
            image = video.read()[1]
        finally:
            video.release()
    return image is not None and (image.shape[1], image.shape[0]) == size


def store_media(
    con: sqlite3.Connection,
    folder: Path,
    *,
    facility: str,
    kind: str,
    source: str,
    stream: BinaryIO,
    capture_ms: int,
    now: int,
    device: str | None = None,
    session: str | None = None,
) -> int:
    """Check everything, then save the file and its record together. Returns the media ID."""
    row = con.execute(
        "SELECT l.image_w, l.image_h FROM facility f JOIN layout l ON l.id = f.current_layout "
        "WHERE f.id = ?",
        (facility,),
    ).fetchone()
    if row is None:
        raise IntakeError("not_found")
    if type(capture_ms) is not int or not 0 < capture_ms <= now + FUTURE_MS:
        raise IntakeError("bad_time")

    folder.mkdir(parents=True, exist_ok=True)
    name = secrets.token_hex(16)
    draft, final = folder / f"{name}.part", None
    try:
        digest, total = hashlib.sha256(), 0
        with draft.open("xb") as file:
            while chunk := stream.read(CHUNK):
                if not total and file_type(chunk, kind) is None:
                    raise IntakeError("unsupported_media")
                total += len(chunk)
                if total > LIMITS[kind]:
                    raise IntakeError("too_large")
                digest.update(chunk)
                file.write(chunk)
        if not total:
            raise IntakeError("bad_image")
        with draft.open("rb") as file:
            ending = file_type(file.read(16), kind)
        if not _readable(draft, kind, (row["image_w"], row["image_h"])):
            raise IntakeError("bad_image")
        with write_tx(con):
            # The same picture with a newer time would make old evidence look fresh.
            same = con.execute(
                "SELECT id FROM media WHERE facility_id = ? AND sha256 = ?",
                (facility, digest.hexdigest()),
            ).fetchone()
            if same:
                raise IntakeError("duplicate", same["id"])
            media = con.execute(
                "INSERT INTO media (facility_id, kind, source, device_id, sha256, stored_name, "
                "original_capture_ms, received_ms, session_label) VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    facility,
                    kind,
                    source,
                    device,
                    digest.hexdigest(),
                    name + ending,
                    capture_ms,
                    now,
                    session,
                ),
            ).lastrowid
            final = folder / (name + ending)
            os.replace(draft, final)
        return media
    except BaseException:
        draft.unlink(missing_ok=True)
        if final:
            final.unlink(missing_ok=True)
        raise
