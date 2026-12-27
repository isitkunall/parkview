"""Hand-worked cases for the delay, trial and environment studies."""

from datetime import datetime, timedelta
from pathlib import Path

import pytest

from parking.study import (
    arrivals,
    between_batches,
    failure_by_age,
    guided,
    idling_co2,
    judge,
    moving_co2,
    pair,
    site_from_file,
    summarise_arrivals,
    summarise_pairs,
    turnover,
    unguided,
)

SITE = site_from_file(Path("layouts/demo-lot.json"))
ALL = list(SITE.bays)
FULL = dict.fromkeys(ALL, "occupied")


def day(*photos, start="2026-01-01T08:00:00"):
    """Each photo lists the bays that are not plainly occupied: bay=(truth, said)."""
    first = datetime.fromisoformat(start)
    return {
        first + timedelta(minutes=5 * i): {b: photo.get(b, ("occupied", "occupied")) for b in ALL}
        for i, photo in enumerate(photos)
        if photo is not None
    }


V = ("vacant", "vacant")


def test_hand_worked_route():
    # E-J 8, J-P1 4, P1-P5 10, P5-M 6, M-J 20, J-Q1 4 = 52. Direct: 8 + 4 = 12.
    assert unguided(SITE, {"B01"}, "A") == ("B01", 52)
    assert guided(SITE, FULL | {"B01": "vacant"}, {"B01"}, "A") == ("B01", 12, "B01", "bay")


def test_recommended_bay_taken_costs_more():
    # Sent to A01 (12), taken; rest of A full; round to B02: 10 + 6 + 20 + 4 + 2.5.
    said = FULL | {"A01": "vacant"}
    assert guided(SITE, said, {"B02"}, "B") == ("B02", 54.5, "A01", "bay")
    one, two = pair(SITE, said, {"B02"}, "B", {})
    assert (one["metres"], two["metres"], two["rerouted"]) == (14.5, 54.5, 1)
    assert summarise_pairs([one, two])["saving"]["median"] == -40  # kept as a loss


def test_nothing_free_and_full_sign():
    # Both zones, then exit: 8 + 14 + 6 + 20 + 14 + 6 + 5 = 73.
    assert unguided(SITE, set(), "A") == ("", 73)
    assert guided(SITE, FULL, set(), "A") == ("", 0, "", "full")
    unsure = FULL | {"A03": "uncertain"}
    assert guided(SITE, unsure, {"B01"}, "A") == ("B01", 52, "", "unknown")
    result = summarise_pairs(pair(SITE, FULL, set(), "A", {}))
    assert result["endings"] == {"left/did_not_enter": 1}
    assert "saving" not in result and result["failure_rate"] is None


def test_errors_are_separated_from_later_changes():
    assert judge("vacant", "vacant") == "good"
    assert judge("vacant", "occupied") == "changed"
    assert judge("occupied", "occupied") == "detection_error"
    assert judge("occupied", "vacant") == "lucky"


def test_car_arriving_between_batches():
    days = {"d": day({"A01": V, "B01": V}, {"B01": V}, {"B01": V})}
    assert between_batches(days)["bay"] == "A01"
    five, ten = (arrivals(SITE, days, n) for n in (5, 10))
    assert [(r["bay"], r["outcome"]) for r in five] == [("A01", "changed"), ("B01", "good")]
    assert [(r["bay"], r["outcome"]) for r in ten] == [("A01", "changed"), ("A01", "changed")]
    assert summarise_arrivals(five)["failure_rate"] == 0.5


def test_failure_by_image_age():
    days = {"d": day({"A01": V, "A02": V}, {"A02": V}, {})}
    ages = failure_by_age(SITE, days)
    # Two images offer a bay. At age 5 the first loses A01, the second loses A02 and its zone.
    assert (ages[0]["sent"], ages[0]["bay_taken"]) == (2, 0)
    assert (ages[5]["sent"], ages[5]["bay_taken"], ages[5]["zone_full"]) == (2, 2, 1)


def test_old_or_missing_image_is_unknown():
    days = {"d": day({"A01": V}, None, {"A01": V})}
    assert [r["outcome"] for r in arrivals(SITE, days, 5)] == ["unknown"]
    assert [r["outcome"] for r in arrivals(SITE, days, 10)] == ["good"]
    assert summarise_arrivals(arrivals(SITE, days, 5))["failure_rate"] is None


def test_turnover_counts():
    moves = turnover({"d": day({"A01": V}, {}, {"A01": V})})
    assert (moves[5]["vacant_seen"], moves[5]["then_occupied"], moves[5]["then_vacant"]) == (
        1,
        1,
        1,
    )
    assert moves[10]["then_occupied"] == 0


def test_co2_matches_the_worked_example():
    assert moving_co2(40) == pytest.approx(4.852)
    assert idling_co2(10, 0.76) == pytest.approx(4.957, abs=0.001)
    assert idling_co2(10, 1.89) == pytest.approx(12.327, abs=0.001)
    assert moving_co2(-40) == -moving_co2(40)  # a longer trip stays a loss
    assert moving_co2(0) == idling_co2(0, 1.89) == 0


def test_zero_baseline_has_no_percentage():
    row = {"metres": 0.0, "bay": "A01", "outcome": "parked", "recommended": "", "rerouted": 0}
    assert summarise_pairs([row, row])["saving"]["mean_percent"] is None
