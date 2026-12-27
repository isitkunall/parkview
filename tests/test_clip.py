import cv2
import numpy as np
import pytest

from parking.clip import ClipError, frames_at


def make(path, seconds=8, fps=5):
    """Each frame's brightness tells its number."""
    video = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, (64, 64))
    for number in range(seconds * fps):
        video.write(np.full((64, 64, 3), 20 + number * 5, np.uint8))
    video.release()
    return path


def number(frame):
    return round((frame.image.mean() - 20) / 5)


def test_five_frames_in_order_and_none_later(tmp_path):
    path = make(tmp_path / "a.avi")
    frames = frames_at(path, 6000)
    assert [round(f.at_ms) for f in frames] == [2000, 3000, 4000, 5000, 6000]
    assert [number(f) for f in frames] == [10, 15, 20, 25, 30]
    between = frames_at(path, 6150)
    assert between[-1].at_ms <= 6150
    assert number(between[-1]) == 30


def test_jump_into_a_longer_clip_gives_true_times(tmp_path):
    video = cv2.VideoWriter(str(tmp_path / "b.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 10, (64, 64))
    for n in range(300):
        video.write(np.full((64, 64, 3), 20 + (n // 10) * 7, np.uint8))
    video.release()
    frames = frames_at(tmp_path / "b.mp4", 25_000)
    assert [round(f.at_ms) for f in frames] == [21_000, 22_000, 23_000, 24_000, 25_000]
    assert [round((f.image.mean() - 20) / 7) for f in frames] == [21, 22, 23, 24, 25]


@pytest.mark.parametrize(("moment", "code"), [(3999, "too_early"), (20_000, "too_few_frames")])
def test_moment_outside_the_recording(tmp_path, moment, code):
    with pytest.raises(ClipError) as error:
        frames_at(make(tmp_path / "a.avi"), moment)
    assert error.value.code == code


def test_empty_cut_and_missing_files(tmp_path):
    whole = make(tmp_path / "a.avi").read_bytes()
    for name, data in (("empty.avi", b""), ("junk.mp4", b"\0\0\0\x18ftypmp42" + b"x" * 200)):
        (tmp_path / name).write_bytes(data)
        with pytest.raises(ClipError) as error:
            frames_at(tmp_path / name, 5000)
        assert error.value.code == "unreadable"
    (tmp_path / "cut.avi").write_bytes(whole[: len(whole) // 3])
    with pytest.raises(ClipError):
        frames_at(tmp_path / "cut.avi", 7000)
    with pytest.raises(ClipError):
        frames_at(tmp_path / "none.avi", 5000)


class Uneven:
    """Stands in for a recording with chosen frame times."""

    def __init__(self, times):
        self.times, self.at = times, -1

    def isOpened(self):  # noqa: N802 - OpenCV name
        return True

    def grab(self):
        self.at += 1
        return self.at < len(self.times)

    def get(self, _):
        return self.times[self.at]

    def retrieve(self):
        return True, np.full((2, 2, 3), self.at, np.uint8)

    def release(self):
        pass


def pick(times):
    return [f.at_ms for f in frames_at("x", 5000, lambda *_: Uneven(times))]


def test_uneven_frame_times():
    assert pick([0, 990, 1500, 1980, 2900, 3999, 4001, 4700, 5001]) == [990, 1980, 2900, 3999, 4700]
    assert pick([0, 990, 2900, 3999, 5000]) == [990, 2900, 3999, 5000]  # one gap is allowed
    for times, code in (
        ([0, 990, 3999, 5000], "too_few_frames"),  # two gaps
        ([0, 990, 1980, 2900, 3999, 5100], "too_few_frames"),  # nothing near the moment
        ([0, 990, 980, 2000], "bad_frame_times"),
        ([0, 0, 0], "bad_frame_times"),
        ([], "unreadable"),
    ):
        with pytest.raises(ClipError) as error:
            pick(times)
        assert error.value.code == code
