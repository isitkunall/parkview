"""Take five frames from a recording for one moment. Never use a later frame.

Times come from the file itself, because phone recordings do not have a steady frame rate.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

BEFORE_MS = (4000, 3000, 2000, 1000, 0)
MAX_GAP_MS = 600
LEAD_MS = 6000


class ClipError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


@dataclass(frozen=True)
class Frame:
    at_ms: float
    image: np.ndarray


def _open(path: Path, start_ms: float) -> cv2.VideoCapture:
    video = cv2.VideoCapture(str(path))
    if start_ms > 0:
        video.set(cv2.CAP_PROP_POS_MSEC, start_ms)
    return video


def frames_at(
    path: Path, moment_ms: int, opener: Callable[[Path, float], cv2.VideoCapture] = _open
) -> list[Frame]:
    """Frames nearest before moment -4, -3, -2, -1 and 0 seconds, oldest first.

    `moment_ms` counts from the start of the recording. The newest frame's time plus the
    recording's start is the capture time of the evidence.
    """
    if moment_ms < BEFORE_MS[0]:
        raise ClipError("too_early")
    wanted = [moment_ms - before for before in BEFORE_MS]
    # Jump close to the moment. If the jump lands too late, read from the start.
    for start in (max(0, wanted[0] - LEAD_MS), 0):
        video = opener(path, start)
        try:
            if not video.isOpened():
                raise ClipError("unreadable")
            found = _collect(video, wanted, jumped=start > 0)
        finally:
            video.release()
        if found is not None:
            break
    if not found:
        raise ClipError("too_few_frames")
    return found


def _collect(video: cv2.VideoCapture, wanted: list[int], jumped: bool) -> list[Frame] | None:
    """None means that the jump landed too late, or past the end."""
    best: dict[int, Frame] = {}
    previous, count = -1.0, 0
    while video.grab():
        at = float(video.get(cv2.CAP_PROP_POS_MSEC))
        if count == 0 and at > wanted[0]:
            return None
        if at <= previous:
            raise ClipError("bad_frame_times")
        previous, count = at, count + 1
        if at > wanted[-1]:
            break
        for target in wanted:
            if target - MAX_GAP_MS <= at <= target:
                good, image = video.retrieve()
                if good:
                    best[target] = Frame(at, image)
                break
    if count == 0:
        if jumped:
            return None
        raise ClipError("unreadable")
    if len(best) < 4 or wanted[-1] not in best:
        raise ClipError("too_few_frames")
    return [best[t] for t in wanted if t in best]


def last_moment(path: Path) -> int:
    """Time of the last readable frame, in whole milliseconds."""
    video = cv2.VideoCapture(str(path))
    try:
        rate, count = video.get(cv2.CAP_PROP_FPS), video.get(cv2.CAP_PROP_FRAME_COUNT)
        length = count / rate * 1000 if rate > 0 and count > 0 else 0
    finally:
        video.release()
    for start in (max(0.0, length - LEAD_MS), 0.0):
        video, last = _open(path, start), None
        try:
            while video.grab():
                last = float(video.get(cv2.CAP_PROP_POS_MSEC))
        finally:
            video.release()
        if last is not None:
            return int(last)
    raise ClipError("unreadable")
