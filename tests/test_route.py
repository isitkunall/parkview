import pytest

from parking.route import best_route, distances, load_map, reachable

from .helpers import BAYS, add_layouts


@pytest.fixture
def con(con):
    add_layouts(con)
    return con


def site(con, name="demo-lot"):
    row = con.execute("SELECT current_layout FROM facility WHERE id = ?", (name,)).fetchone()
    return load_map(con, row[0])


def test_distances_match_the_design(con):
    s = site(con)
    found = {b: best_route(s, [b]).metres for b in BAYS}
    for n, metres in enumerate((12, 14.5, 17, 19.5, 22), 1):
        assert found[f"A0{n}"] == found[f"B0{n}"] == metres


def test_nearest_then_lower_id(con):
    s = site(con)
    assert best_route(s, BAYS).bay == "A01"
    assert best_route(s, ["B03", "A03"]).bay == "A03"
    assert best_route(s, ["A05", "B02"]).bay == "B02"
    assert best_route(s, []) is None


def test_path_and_text_agree(con):
    s = site(con)
    a, b = best_route(s, ["A03"]), best_route(s, ["B02"])
    assert a.path == ["E", "J", "P1", "P2", "P3"]
    assert a.steps == [
        "At the junction turn left into Zone A.",
        "A03 is the third bay on your right.",
    ]
    assert b.path == ["E", "J", "Q1", "Q2"]
    assert b.steps == [
        "At the junction turn right into Zone B.",
        "B02 is the second bay on your left.",
    ]
    assert a.points[-1] == s.nodes["P3"]
    for bay in BAYS:
        route = best_route(s, [bay])
        assert route.path[-1] == s.bays[bay]["node"]
        assert ("left into Zone A" in route.steps[0]) == (bay[0] == "A")


def test_reroute_from_a_taken_bay(con):
    s = site(con)
    near = best_route(s, ["A04", "B01"], start="P3")
    assert (near.bay, near.metres) == ("A04", 2.5)
    assert near.steps == ["Continue ahead.", "A04 is the first bay on your right."]
    far = best_route(s, ["B01"], start="P5")
    assert (far.bay, far.metres) == ("B01", 30)
    assert far.path == ["P5", "M", "J", "Q1"]
    assert "return lane" in far.steps[0]
    assert far.steps[1] == "B01 is the first bay on your left."


def test_one_way_and_closed_lanes(con):
    assert "P1" not in distances(site(con), "X")
    assert best_route(site(con), ["A01"], start="P5").metres > 20  # never backwards
    con.execute("UPDATE lane SET is_open = 0 WHERE from_node = 'P3' AND to_node = 'P4'")
    assert reachable(site(con)) == set(BAYS) - {"A04", "A05"}
    assert best_route(site(con), ["A05"]) is None
    con.execute("UPDATE lane SET is_open = 0 WHERE from_node = 'J'")
    assert reachable(site(con)) == set()


def test_straight_site(con):
    route = best_route(site(con, "sample-two"), ["C02"])
    assert route.metres == 7.5
    assert route.steps == [
        "Drive straight ahead into Zone C.",
        "C02 is the second bay on your right.",
    ]
