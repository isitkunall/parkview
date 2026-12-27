"""Makes a 10-second clip that repeats one photo. It tests clip handling, not real video.

Run: python scripts/make_clip.py PHOTO.jpg CLIP.mp4
"""

import sys
from pathlib import Path

import cv2
import numpy as np


def make_clip(photo: Path, out: Path) -> None:
    image = cv2.imdecode(np.frombuffer(photo.read_bytes(), np.uint8), cv2.IMREAD_COLOR)
    size = (image.shape[1], image.shape[0])
    writer = cv2.VideoWriter(str(out), cv2.VideoWriter_fourcc(*"mp4v"), 10, size)
    for _ in range(100):
        writer.write(image)
    writer.release()


if __name__ == "__main__":
    make_clip(Path(sys.argv[1]), Path(sys.argv[2]))
