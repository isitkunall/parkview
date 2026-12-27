"""Colours of the bays. The page audit skips text inside drawings, so it is checked here."""

import re

import pytest

from .helpers import ROOT

CSS = (ROOT / "parking/static/css/tokens.css").read_text(encoding="utf-8")
COLOURS = dict(re.findall(r"--([\w-]+): (#[0-9a-f]{6});", CSS))


def light(colour):
    parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    red, green, blue = (v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in parts)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast(one, two):
    low, high = sorted((light(one), light(two)))
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize(
    "text, ground",
    [
        ("white", "free"),
        ("white", "taken"),
        ("ink", "ending"),
        ("bay-free-ink", "bay-free"),
        ("bay-ink", "bay-taken"),
        ("bay-ink", "bay-wait"),
        ("bay-end-ink", "bay-end"),
        ("ink", "marking-up"),
        ("on-dark", "asphalt-up"),
        ("white", "other"),
        ("ink", "marking"),
        ("paint", "asphalt"),
        ("marking", "asphalt"),
        ("soft", "paint"),
    ],
)
def test_state_colours_have_contrast(text, ground):
    assert contrast(COLOURS[text], COLOURS[ground]) >= 4.5


def test_out_of_date_bays_have_contrast():
    parts = (ROOT / "parking/static/css/parts.css").read_text(encoding="utf-8")
    fill = re.search(r"\.map \.s-no_data \.floor \{ fill: (#\w{6})", parts).group(1)
    assert contrast(COLOURS["white"], fill) >= 4.5
