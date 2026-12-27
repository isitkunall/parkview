"""Decide from one picture whether each bay is vacant, occupied or uncertain.

Runs on the laptop. The score compares a bay with the same bay when empty. It is a
diagnostic number, not a probability, and must never be shown as a percentage.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import cv2
import numpy as np

METHOD = "opencv-edges-1"
MARGIN = 0.9
SEARCH_PX = 30
MATCH = 0.5
AGREE_PX = 4
MIN_PATCHES = 3
MAX_SHIFT_PX = 8
NEEDED_FRAMES = 4


class VisionError(Exception):
    """The settings do not belong to this layout or picture."""


@dataclass(frozen=True)
class BayResult:
    state: str
    score: float | None
    reason: str


@dataclass(frozen=True)
class Result:
    """`reason` is empty when the picture was usable. Otherwise there are no bay results."""

    reason: str
    bays: dict[str, BayResult] = field(default_factory=dict)
    shift_px: float | None = None
    roi: str = ""


def roi_version(layout: dict) -> str:
    parts = [layout["reference_sha256"], [[b["id"], b["polygon"]] for b in layout["bays"]]]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()[:12]


def to_grey(image: np.ndarray) -> np.ndarray:
    return cv2.GaussianBlur(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (3, 3), 0)


def _outline_strength(grey: np.ndarray) -> np.ndarray:
    grey = grey.astype(np.float32)
    x, y = cv2.Sobel(grey, cv2.CV_32F, 1, 0), cv2.Sobel(grey, cv2.CV_32F, 0, 1)
    return cv2.GaussianBlur(cv2.magnitude(x, y), (5, 5), 0)


def quality(grey: np.ndarray) -> tuple[float, float]:
    """Brightness and sharpness."""
    return float(grey.mean()), float(cv2.Laplacian(grey, cv2.CV_64F).var())


class Camera:
    """Everything that belongs to one fixed view."""

    def __init__(self, layout: dict, reference: np.ndarray, patches: dict[str, list[int]]) -> None:
        self.layout, self.roi = layout, roi_version(layout)
        self.width, self.height = layout["image_size"]
        self.bays = {}
        for bay in layout["bays"]:
            points = np.array(bay["polygon"], float)
            middle = points.mean(axis=0)
            points = np.round(middle + (points - middle) * MARGIN).astype(np.int32)
            x, y, w, h = cv2.boundingRect(points)
            mask = np.zeros((h, w), np.uint8)
            cv2.fillPoly(mask, [points - (x, y)], 1)
            column, row = np.meshgrid(np.arange(w) * 2 // w, np.arange(h) * 2 // h)
            quarters = [(mask > 0) & (column == i) & (row == j) for i in (0, 1) for j in (0, 1)]
            self.bays[bay["id"]] = (slice(y, y + h), slice(x, x + w), mask > 0, quarters)
        grey = to_grey(reference)
        strength = _outline_strength(grey)
        self.patches = [(x, y, strength[y : y + h, x : x + w]) for x, y, w, h in patches.values()]
        self.empty = self.features(grey)

    def features(self, grey: np.ndarray) -> dict[str, tuple[float, float]]:
        """Share of edge pixels and of locally contrasting pixels inside each bay."""
        edges = cv2.Canny(grey, 50, 150) > 0
        contrast = np.zeros(grey.shape, bool)
        for picture in (grey, 255 - grey):
            contrast |= (
                cv2.adaptiveThreshold(
                    picture, 255, cv2.ADAPTIVE_THRESH_MEAN_C, cv2.THRESH_BINARY_INV, 51, 15
                )
                > 0
            )
        return {
            bay: (float(edges[r, c][mask].mean()), float(contrast[r, c][mask].mean()))
            for bay, (r, c, mask, _) in self.bays.items()
        }

    def flatness(self, grey: np.ndarray) -> dict[str, float]:
        """Variation in the plainest quarter of each bay. Real ground is never perfectly plain."""
        return {
            bay: float(min(grey[r, c][q].std() for q in quarters))
            for bay, (r, c, _, quarters) in self.bays.items()
        }

    def shift(self, grey: np.ndarray) -> float | None:
        """How far fixed objects moved, in pixels. None if the view is not recognised."""
        strength, moves = _outline_strength(grey), []
        for x, y, patch in self.patches:
            h, w = patch.shape
            left, top = max(0, x - SEARCH_PX), max(0, y - SEARCH_PX)
            area = strength[top : y + h + SEARCH_PX, left : x + w + SEARCH_PX]
            _, score, _, place = cv2.minMaxLoc(cv2.matchTemplate(area, patch, cv2.TM_CCOEFF_NORMED))
            if score >= MATCH:
                moves.append((place[0] + left - x, place[1] + top - y))
        if len(moves) < MIN_PATCHES:
            return None
        moves = np.array(moves, float)
        near = moves[np.linalg.norm(moves - np.median(moves, axis=0), axis=1) <= AGREE_PX]
        if len(near) < MIN_PATCHES:
            return None
        return float(np.linalg.norm(near.mean(axis=0)))


@dataclass(frozen=True)
class Settings:
    """Frozen numbers from calibration."""

    roi: str
    edge_scale: float
    contrast_scale: float
    low: float
    high: float
    min_light: float
    min_sharpness: float
    min_variation: float
    patches: dict[str, list[int]]
    method: str = METHOD

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.__dict__, indent=1) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> Settings:
        try:
            settings = cls(**json.loads(path.read_text(encoding="utf-8")))
            good = settings.method == METHOD and 0 < settings.low < settings.high
        except (OSError, TypeError, ValueError) as error:
            raise VisionError("The detection settings cannot be read.") from error
        if not good:
            raise VisionError("The detection settings are for another method or are wrong.")
        return settings


def score(now: tuple[float, float], empty: tuple[float, float], edge: float, area: float) -> float:
    """0 is like the empty bay, about 1 is like a typical parked car."""
    return ((now[0] - empty[0]) / edge + (now[1] - empty[1]) / area) / 2


class Detector:
    def __init__(self, camera: Camera, settings: Settings) -> None:
        if settings.roi != camera.roi:
            raise VisionError("The detection settings belong to another layout.")
        self.camera, self.settings = camera, settings

    def analyse(self, image: np.ndarray) -> Result:
        """Check the whole picture first, then each bay."""
        camera, s = self.camera, self.settings
        if image.shape != (camera.height, camera.width, 3):
            raise VisionError("The picture size does not match the layout.")
        grey = to_grey(image)
        light, sharpness = quality(grey)
        if light < s.min_light:
            return Result("too_dark", roi=camera.roi)
        if sharpness < s.min_sharpness:
            return Result("blurred", roi=camera.roi)
        moved = camera.shift(grey)
        if moved is None:
            return Result("view_not_recognised", roi=camera.roi)
        if moved > MAX_SHIFT_PX:
            return Result("camera_moved", shift_px=moved, roi=camera.roi)
        variation, bays = camera.flatness(grey), {}
        for bay, now in camera.features(grey).items():
            value = round(score(now, camera.empty[bay], s.edge_scale, s.contrast_scale), 3)
            if variation[bay] < s.min_variation:
                bays[bay] = BayResult("uncertain", value, "covered")
            elif value <= s.low:
                bays[bay] = BayResult("vacant", value, "like_empty")
            elif value >= s.high:
                bays[bay] = BayResult("occupied", value, "like_car")
            else:
                bays[bay] = BayResult("uncertain", value, "between_limits")
        return Result("", bays, round(moved, 1), camera.roi)

    def combine(self, results: list[Result]) -> Result:
        """Clip result: at least four of five frames must agree on a bay."""
        usable = [r for r in results if not r.reason]
        if len(usable) < NEEDED_FRAMES:
            reasons = Counter(r.reason for r in results if r.reason)
            reason = reasons.most_common(1)[0][0] if reasons else "too_few_frames"
            return Result(reason, roi=self.camera.roi)
        bays = {}
        for bay in self.camera.bays:
            state, votes = Counter(r.bays[bay].state for r in usable).most_common(1)[0]
            value = float(np.median([r.bays[bay].score for r in usable]))
            if state != "uncertain" and votes >= NEEDED_FRAMES:
                bays[bay] = BayResult(state, value, "frames_agree")
            else:
                bays[bay] = BayResult("uncertain", value, "frames_disagree")
        return Result("", bays, max(r.shift_px for r in usable), self.camera.roi)
