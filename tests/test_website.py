"""The public website: honest numbers, a working search, and the design rules."""

import csv
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from parking import site as website
from parking.clock import ReplayClock
from parking.web import create_app

from .conftest import START
from .helpers import ROOT, add_layouts, service, show
from .test_browser import edge  # noqa: F401 - shared fixture
from .test_pages import text

STATIC = ROOT / "parking" / "static"
TEMPLATES = ROOT / "parking" / "templates"
DATA = ROOT / "evidence" / "data"


@pytest.fixture
def client(config, con):
    add_layouts(con)
    show(con, START, vacant=["A03", "B02"])
    return create_app(config, lambda: START).test_client()


# ---- homepage ------------------------------------------------------------


def test_homepage_uses_the_live_result(client, con):
    words, _ = text(client, "/")
    assert "2 spaces available" in words
    ReplayClock().advance(con, 1000)
    show(con, START + 1000, vacant=["A03"])
    assert "1 space available" in text(client, "/")[0]


def test_technology_shows_one_stored_result(client):
    check = json.loads((ROOT / "parking/data/hero.json").read_text(encoding="utf-8"))
    words, html = text(client, "/technology")
    photo = html[html.index("img/hero.jpg") : html.index("img/sunny.jpg")]
    outlines = re.findall(r'<polygon class="p-(\w+)"', photo)
    assert len(outlines) == len(check["bays"]) == 10
    empty = [b for b in check["bays"].values() if b["state"] == "vacant"]
    assert outlines.count("vacant") == len(empty) == 6 and "6 of 10 bays empty" in words
    layout = json.loads((ROOT / "layouts/b7-lot.json").read_text(encoding="utf-8"))
    assert set(check["bays"]) == {b["id"] for b in layout["bays"]}


def test_booking_bar_opens_the_right_page(client):
    def goes(query):
        reply = client.get(f"/start?{query}", base_url="http://localhost")
        return reply.status_code, reply.headers.get("Location")

    assert goes("site=b7-lot&when=now&stay=120") == (302, "/f/b7-lot?stay=120")
    assert goes("site=b7-lot&when=later&stay=30") == (302, "/f/b7-lot/request?stay=30")
    assert goes("site=nowhere")[0] == 404
    assert goes("site=b7-lot&stay=99999")[1].endswith("stay=60")
    _, html = text(client, "/f/b7-lot?stay=120")
    assert re.search(r'name="stay_minutes"[^>]*value="120"', html)


@pytest.mark.parametrize("still", [False, True])
def test_hero_ends_with_the_finished_picture(client, edge, still):  # noqa: F811
    with service(client.application) as base:
        context = edge.new_context(
            base_url=base, reduced_motion="reduce" if still else "no-preference"
        )
        page, errors = context.new_page(), []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto("/")
        page.wait_for_timeout(300 if still else 1800)
        parts = page.locator(".shot, .phone, .board, .pass-move").evaluate_all(
            "all => all.map(e => [getComputedStyle(e).opacity, getComputedStyle(e).transform])"
        )
        assert parts == [["1", "none"]] * 4  # everything lies in its place
        assert errors == []
        context.close()


def test_home_works_without_scripts(client, edge):  # noqa: F811
    with service(client.application) as base:
        context = edge.new_context(base_url=base, java_script_enabled=False)
        page = context.new_page()
        page.goto("/")
        expect(page.locator(".shot img")).to_be_visible()
        page.get_by_role("button", name="Search availability").click()
        expect(page).to_have_url(re.compile("/f/b7-lot"))
        context.close()


# ---- find ----------------------------------------------------------------


def test_find_by_area(client):
    words, _ = text(client, "/find?area=yelahanka")
    assert "The Galleria Mall" in words and "Orion Mall Rajajinagar" not in words
    words, _ = text(client, "/find?area=Mysuru")
    assert 'no car park near "Mysuru"' in words and "Test b7-lot" in words
    _, html = text(client, "/find?free=1")
    found = " ".join(re.findall(r'<article class="spot live">.*?</article>', html, re.S))
    assert "Test b7-lot" in found and "Test sample-two" not in found


def test_real_malls_never_get_a_number(client):
    places = json.loads((ROOT / "parking/data/places.json").read_text(encoding="utf-8"))["places"]
    _, html = text(client, "/find")
    for place in places:
        card = re.search(
            rf'<article class="spot"><div><h3>{place["name"]}.*?</article>', html, re.S
        )
        assert "Not connected" in card.group(0)
        assert not re.search(r"\d", re.sub(r"<[^>]+>", "", card.group(0)))


def test_search_words_are_shown_safely(client):
    _, html = text(client, "/find?area=%3Cscript%3Ealert(1)%3C/script%3E")
    assert "<script>alert" not in html


# ---- numbers -------------------------------------------------------------


def test_impact_numbers_equal_the_stored_evidence(client):
    study = website.stored("study")
    drives = {}
    for name in ("062-simulated.csv",):
        with (DATA / name).open(encoding="utf-8-sig", newline="") as file:
            for r in csv.DictReader(file):
                drives.setdefault(r["trial"], {})[r["arm"]] = r
    for example in study["examples"]:
        for arm in ("guided", "unguided"):
            row = drives[example["trial"]][arm]
            assert example[arm] == {"bay": row["bay"], "metres": float(row["metres"])}
    saved = [
        float(d["unguided"]["metres"]) - float(d["guided"]["metres"])
        for t, d in drives.items()
        if "-90%-" in t and len(d) == 2 and d["guided"]["bay"] and d["unguided"]["bay"]
    ]
    assert sorted(saved)[len(saved) // 2] == study["saving"]["90%"]["median"] == 0
    words, _ = text(client, "/technology")
    for value in (
        study["precision"],
        study["days"][2]["precision"],
        study["saving"]["90%"]["mean"],
    ):
        assert f"{value:g}" in words
    for label in ("Simulated", "Measured", "Estimated"):
        assert label in words


def test_no_carbon_or_popularity_claims(client):
    for path in ("/", "/find", "/how-it-works", "/technology", "/help", "/about"):
        words = text(client, path)[0].lower()
        for claim in (
            "kg co",
            "% less co",
            "saves fuel",
            "trees",
            "customers",
            "rating",
            "trusted by",
        ):
            assert claim not in words, (path, claim)


# ---- design rules --------------------------------------------------------


def test_pages_have_no_inline_code():
    """The browser rules of this website would block it."""
    for file in TEMPLATES.rglob("*.html"):
        html = file.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)", html), file
        assert not re.search(r'\sstyle="|\son\w+="', html), file


def test_no_placeholder_links_or_emoji():
    for file in (*TEMPLATES.rglob("*.html"), *STATIC.rglob("*.js")):
        words = file.read_text(encoding="utf-8")
        if "vendor" in file.parts:
            continue
        assert 'href="#"' not in words and "lorem" not in words.lower(), file
        assert not re.search("[\U0001f300-\U0001faff\u2600-\u27bf]", words), file


def test_everything_is_stored_on_the_laptop():
    for file in STATIC.rglob("*.css"):
        assert "http" not in file.read_text(encoding="utf-8"), file
    for file in TEMPLATES.rglob("*.html"):
        for link in re.findall(
            r'(?:src|<link[^>]*href)="([^"]+)"', file.read_text(encoding="utf-8")
        ):
            assert link.startswith("{{ url_for("), (file, link)
    for name in ("fonts/overpass.woff2", "fonts/overpass-LICENSE.txt", "vendor/jsQR.js"):
        assert (STATIC / name).stat().st_size > 1000


def test_colours_come_from_the_tokens():
    """Other files name a colour, except on pictures where white and shadows are drawn."""
    known = Path(STATIC / "css/tokens.css").read_text(encoding="utf-8")
    names = set(re.findall(r"(--[\w-]+):", known)) | {
        "--behind",
        "--notch",
        "--long",
        "--page",
        "--u",
    }
    for file in (STATIC / "css").glob("*.css"):
        used = set(re.findall(r"var\((--[\w-]+)", file.read_text(encoding="utf-8")))
        assert used <= names, (file.name, used - names)


def test_visitors_see_the_product_name_and_no_demo_labels(client):
    """D-020. The stored photos and simulated time are still named on every page."""
    pages = ("/", "/find", "/how-it-works", "/technology", "/scan", "/help", "/about", "/me")
    pages += ("/f/b7-lot", "/f/b7-lot/request", "/f/b7-lot/sign")
    for path in pages:
        words, html = text(client, path)
        assert "BaySense" in html, path
        for old in ("Khaali", "ParkLens", "demo", "preview", "trial", "sample", "prototype"):
            visible = words.replace("Test sample-two", "")  # a car park made for the tests
            assert not re.search(rf"\b{old}", visible, re.I), (path, old)
            assert not re.search(rf'(?:alt|aria-label|title|placeholder)="[^"]*\b{old}', html, re.I)
        assert '<p class="mode">' in html, path  # says where the data comes from
