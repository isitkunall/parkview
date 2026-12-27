# ruff: noqa: E501 - the page script is easier to read in long lines
"""Every screen in Edge: names, order, contrast, sizes, widths and keyboard use.

Set SCREENS to a folder to save pictures.
"""

import os
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

from parking.clock import ReplayClock
from parking.web import create_app

from .conftest import PASSPHRASE, START
from .helpers import MIN, add_layouts, service, show
from .test_browser import edge  # noqa: F401 - shared fixture

WIDTHS = ((320, 640), (390, 844), (768, 1024), (1366, 768), (1920, 1080))
LONG = "Extraordinarily-Long-Shopping-Centre Basement Two Visitor Parking (schematic)"
AUDIT = """() => {
  const bad = [], seen = (e) => e.getClientRects().length && getComputedStyle(e).visibility !== 'hidden';
  const about = (e) => e.tagName + '.' + (e.className.baseVal ?? e.className) + ' ' + (e.innerText || e.value || '').slice(0, 30);
  const rgb = (s) => (s.match(/[\\d.]+/g) || []).map(Number);
  const light = (c) => { const [r, g, b] = c.map((v) => (v /= 255) <= .03928 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
  const back = (e) => { for (; e; e = e.parentElement) { const c = rgb(getComputedStyle(e).backgroundColor); if (c.length === 3 || c[3] > 0) return c.slice(0, 3); } return [255, 255, 255]; };
  if (document.documentElement.scrollWidth > innerWidth) bad.push('sideways ' + document.documentElement.scrollWidth);
  if (!document.title || document.documentElement.lang !== 'en') bad.push('title or language');
  if (document.querySelectorAll('h1').length !== 1) bad.push('h1 count');
  let level = 1;
  for (const h of document.querySelectorAll('h1,h2,h3,h4')) { if (!seen(h)) continue; const n = +h.tagName[1]; if (n > level + 1) bad.push('heading jump ' + about(h)); level = n; }
  const ids = [...document.querySelectorAll('[id]')].map((e) => e.id);
  ids.filter((id, i) => ids.indexOf(id) !== i).forEach((id) => bad.push('repeated id ' + id));
  for (const e of document.querySelectorAll('img')) if (!e.alt) bad.push('picture without text');
  for (const e of document.querySelectorAll('input:not([type=hidden]),select')) if (seen(e) && !e.labels.length && !e.getAttribute('aria-label')) bad.push('no label ' + about(e));
  for (const e of document.querySelectorAll('a,button,summary')) if (seen(e) && !e.innerText.trim() && !e.getAttribute('aria-label')) bad.push('no name ' + about(e));
  for (const e of document.querySelectorAll('a.button,a.link,li > a,button,input:not([type=hidden]),select,summary')) {
    if (!seen(e) || e.closest('.plain-list')) continue; const r = (e.type === 'checkbox' ? e.closest('label') : e).getBoundingClientRect(); if (r.height < 43.5 || r.width < 43.5) bad.push(`small ${Math.round(r.width)}x${Math.round(r.height)} ` + about(e)); }
  const keys = [...document.querySelectorAll('button,.button')].filter(seen).map((e) => [e, e.getBoundingClientRect()]);
  keys.forEach(([a, p], i) => keys.slice(i + 1).forEach(([b, q]) => { const x = Math.max(p.left, q.left) - Math.min(p.right, q.right), y = Math.max(p.top, q.top) - Math.min(p.bottom, q.bottom); if (x < 7.5 && y < 7.5) bad.push('buttons too close ' + about(a) + ' / ' + about(b)); }));
  const walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walk.nextNode()) {
    const e = walk.currentNode.parentElement; if (!walk.currentNode.textContent.trim() || !seen(e) || e.closest('svg,:disabled,script,noscript')) continue;
    if (e.closest('.map-tools,.tip,.skip,.visually-hidden')) continue;
    const s = getComputedStyle(e), size = parseFloat(s.fontSize), a = light(rgb(s.color).slice(0, 3)), b = light(back(e));
    const ratio = (Math.max(a, b) + .05) / (Math.min(a, b) + .05), need = size >= 24 || (size >= 18.6 && +s.fontWeight >= 700) ? 3 : 4.5;
    if (ratio < need) bad.push(`contrast ${ratio.toFixed(1)} ` + about(e));
    if (size < 14) bad.push('text under 14 px ' + about(e));
    const r = e.getBoundingClientRect(); if (r.right > innerWidth + 1 || r.left < -1) bad.push('cut off ' + about(e)); }
  return bad; }"""


@pytest.fixture
def server(config, con):
    add_layouts(con)
    with service(create_app(config, lambda: START)) as base:
        yield base


@pytest.fixture
def page(server, edge):  # noqa: F811
    context = edge.new_context(base_url=server)
    context.set_default_timeout(5000)
    yield context.new_page()
    context.close()


def look(page, name, widths=WIDTHS):
    """Audit this screen at every width. Returns readable problems."""
    found = []
    for width, height in widths:
        page.set_viewport_size({"width": width, "height": height})
        page.evaluate("document.querySelectorAll('details').forEach((d) => { d.open = true; })")
        # Entrances run once. The finished page is judged, not a moment on the way.
        page.evaluate(
            "for (const a of document.getAnimations())"
            " if (a.timeline === document.timeline) a.finish()"
        )
        found += [f"{name} at {width}: {problem}" for problem in page.evaluate(AUDIT)]
        if folder := os.environ.get("SCREENS"):
            page.screenshot(path=Path(folder) / f"{name}-{width}.png", full_page=True)
    return found


def press(page, name):
    page.get_by_role("button", name=name).click()


def login(page):
    page.goto("/operator/login")
    page.get_by_label("Passphrase").fill(PASSPHRASE)
    press(page, "Log in")
    expect(page.get_by_role("heading", name="Operator", exact=True)).to_be_visible()


def test_public_screens(page, con):
    problems = []

    def see(name, path):
        page.goto(path)
        problems.extend(look(page, name))

    see("no-image", "/f/demo-lot")
    show(con, START, vacant=["A01", "A03", "B02"], uncertain=["B05"])
    for name, path in (
        ("home", "/"),
        ("phone", "/f/demo-lot"),
        ("plan", "/f/demo-lot/request"),
        ("no-booking", "/me"),
        ("missing", "/f/nowhere"),
        ("login", "/operator/login"),
    ):
        see(name, path)
    con.execute("UPDATE facility SET name = ?", (LONG,))
    see("long-name", "/f/demo-lot")
    con.execute("UPDATE facility SET is_open = 0")
    see("closed", "/f/demo-lot")
    con.execute("UPDATE facility SET is_open = 1")
    ReplayClock().advance(con, MIN)
    show(con, START + MIN)
    see("full", "/f/demo-lot")
    ReplayClock().advance(con, 8 * MIN)
    see("unknown", "/f/demo-lot")
    assert problems == []


def test_booking_screens(page, con):
    show(con, START, vacant=["B02"])
    page.goto("/f/demo-lot")
    problems = []
    press(page, "Hold a space")
    expect(page.locator(".held")).to_be_visible()
    problems += look(page, "held")
    press(page, "I have parked")
    expect(page.locator(".badge").first).to_have_text("In use")
    problems += look(page, "in-use")
    ReplayClock().advance(con, 52 * MIN)
    page.reload()
    problems += look(page, "ending-soon")
    ReplayClock().advance(con, 30 * MIN)
    page.reload()
    problems += look(page, "overdue")
    page.goto("/f/demo-lot/request")
    press(page, "Send request")
    expect(page.locator(".code-card")).to_be_visible()
    problems += look(page, "requested")
    assert problems == []


def test_operator_screens(page, con):
    show(con, START, vacant=["B02"])
    problems = []
    page.goto("/operator/login")
    page.get_by_label("Passphrase").fill("wrong")
    press(page, "Log in")
    expect(page.locator("#problem")).to_be_focused()
    problems += look(page, "login-refused")
    login(page)
    problems += look(page, "operator")
    assert problems == []


@pytest.mark.parametrize("theme", ["light", "dark"])
def test_sign_fits_without_scrolling(page, con, theme):
    problems = []
    for name, vacant in (("free", ["A01", "B02"]), ("full", [])):
        ReplayClock().advance(con, MIN)
        show(con, ReplayClock().now(con), vacant=vacant)
        page.goto(f"/f/demo-lot/sign?theme={theme}")
        problems += look(page, f"sign-{theme}-{name}", WIDTHS[3:])
        assert page.evaluate("document.documentElement.scrollHeight <= innerHeight")
        lowest = "Math.max(...[...document.querySelectorAll('main *:not(svg *)')].map(e => e.getBoundingClientRect().bottom))"
        assert page.evaluate(lowest) <= page.viewport_size["height"] + 1
    assert problems == []


@pytest.mark.parametrize("words", ["Full", "No spaces confirmed", "Availability unknown"])
def test_sign_words_are_large(page, con, words):
    """A driver reads them from the car: letters at least 6% of the screen height."""
    unsure = ["A01"] if words == "No spaces confirmed" else []
    show(con, START, vacant=[], uncertain=unsure)
    if words == "Availability unknown":
        ReplayClock().advance(con, 60 * MIN)
    problems = []
    for width, height in ((1280, 720), (1366, 768), (1920, 1080)):
        page.set_viewport_size({"width": width, "height": height})
        page.goto("/f/demo-lot/sign")
        size = page.locator(".words:visible").evaluate(
            "e => parseFloat(getComputedStyle(e).fontSize)"
        )
        assert size >= 0.06 * height, (words, width, size)
        problems += look(page, words, [(width, height)])
    assert problems == []


def test_website_and_staff_pages_at_every_width(page, con):
    show(con, START, vacant=["A03"])
    problems = []
    for name in ("find", "how-it-works", "technology", "scan", "help", "about"):
        page.goto(f"/{name}")
        problems += look(page, name)
    login(page)
    for name in ("vision", "bookings", "check", "phone"):
        page.goto(f"/operator/{name}")
        problems += look(page, name)
    assert problems == [], "\n".join(problems)


def tab_to(page, words):
    """Only the Tab key. The focus must always be visible."""
    for _ in range(40):
        page.keyboard.press("Tab")
        text, line = page.evaluate(
            "() => { const e = document.activeElement; const l = e.labels && e.labels[0];"
            " return [(l || e).innerText || '', getComputedStyle(e).outlineStyle]; }"
        )
        if text:
            assert line != "none", text
        if words in text:
            return
    raise AssertionError(f"'{words}' cannot be reached with the keyboard")


def test_whole_visit_with_only_a_keyboard(page, con):
    show(con, START, vacant=["B02"])
    page.goto("/f/demo-lot")
    page.get_by_text("Zone B has spaces").click()
    route = page.locator(".steps").inner_text()
    assert "turn right into Zone B" in route  # complete without the map
    page.goto("/f/demo-lot")  # the Tab key starts at the top again
    tab_to(page, "How many minutes")
    page.keyboard.press("Control+A")
    page.keyboard.type("5")
    page.keyboard.press("Enter")  # refused by the page; the field keeps the focus
    assert page.evaluate("document.activeElement.id") == "stay"
    page.keyboard.press("Control+A")
    page.keyboard.type("60")
    show(con, START + 1)  # the bay fills before the form is sent
    ReplayClock().advance(con, 1000)
    page.keyboard.press("Enter")
    expect(page.locator("#problem")).to_be_focused()  # the reason is read out first

    show(con, START + 1000, vacant=["B02"])
    page.goto("/f/demo-lot")
    tab_to(page, "Hold a space")
    page.keyboard.press("Enter")
    expect(page.locator(".held")).to_be_visible()
    tab_to(page, "I have parked")
    page.keyboard.press("Enter")
    expect(page.locator(".badge").first).to_have_text("In use")
    tab_to(page, "Extend")
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_contain_text("11:15")
    tab_to(page, "Leave now")
    page.keyboard.press("Enter")
    tab_to(page, "Yes, I am leaving")
    page.keyboard.press("Enter")
    expect(page.locator("main")).to_contain_text("Thank you")


def test_every_state_has_a_word_and_an_icon(page, con):
    show(con, START, vacant=["B02"], uncertain=["A01"])
    page.goto("/f/demo-lot")
    page.get_by_text("All bays as a list").click()
    for badge in page.locator("details .badge").all():
        assert re.search(r"[A-Z][a-z]+", badge.inner_text())
        assert badge.locator("svg path").count() == 1
    assert page.locator("details .list li").count() == page.locator("svg.map .bay").count() == 10


def test_text_at_double_size(page, con):
    """Browser zoom 200% on a 640 px phone view leaves 320 px. Larger text alone is tried here."""
    show(con, START, vacant=["B02"])
    page.set_viewport_size({"width": 390, "height": 844})
    for path in ("/", "/f/demo-lot", "/me", "/f/demo-lot/request", "/operator/login"):
        page.goto(path)
        page.evaluate(
            "() => { const sizes = [...document.querySelectorAll('main *')].map((e) =>"
            " [e, parseFloat(getComputedStyle(e).fontSize)]); for (const [e, s] of sizes)"
            " if (!e.closest('svg')) e.style.fontSize = 2 * s + 'px'; }"
        )
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), path
