"""Plays the five-minute demo in Edge, twice from reset, and checks every step.

Run while scripts/start.ps1 is running, with the test packages installed:
python scripts/rehearse.py PASSPHRASE_FILE CLIP.mp4 PICTURE_FOLDER [ADDRESS]

This proves the software steps. It is not a rehearsal by people, and no phone scans anything.
"""

import json
import sys
import time
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

BASE = sys.argv[4] if len(sys.argv) > 4 else "http://127.0.0.1:8000"


def press(page, name):
    page.get_by_role("button", name=name).first.click()


class Show:
    def __init__(self, browser, phrase, clip, pictures):
        self.clip, self.pictures, self.times = clip, pictures, []
        phone = {"viewport": {"width": 390, "height": 844}}
        self.contexts = [browser.new_context(base_url=BASE, **o) for o in ({}, {}, phone, phone)]
        self.staff, self.sign, self.one, self.two = (c.new_page() for c in self.contexts)
        self.sign.set_viewport_size({"width": 1366, "height": 768})
        self.staff.goto("/operator/login")
        self.staff.get_by_label("Passphrase").fill(phrase)
        press(self.staff, "Log in")
        self.began = time.perf_counter()

    def done(self, what, picture=None):
        now = time.perf_counter()
        self.times.append((what, round(now - self.began, 1)))
        self.began = now
        if picture:
            name, page = picture
            page.wait_for_timeout(1800)  # page change and route line have finished
            page.screenshot(path=self.pictures / f"{name}.png")
            self.began = time.perf_counter()

    def next(self, step):
        self.staff.goto("/operator")
        press(self.staff, "Next snapshot")
        expect(self.staff.locator("main")).to_contain_text(f"Snapshot {step} of 10")
        expect(self.staff.get_by_text("Image checks: ready")).to_be_visible(timeout=15000)
        self.sign.goto("/f/demo-lot/sign")

    def badge(self, bay):
        self.one.goto("/f/demo-lot")
        self.one.get_by_text("All bays as a list").click()
        return self.one.locator("details .list li", has_text=bay).locator(".badge").inner_text()

    def play(self):
        staff, sign, one, two = self.staff, self.sign, self.one, self.two
        staff.goto("/operator")
        staff.get_by_text("Start again", exact=True).click()
        staff.get_by_label("To start again").fill("RESET")
        press(staff, "Reset replay")
        expect(staff.locator("main")).to_contain_text("Snapshot 0 of 10")
        self.next(1)
        expect(sign.locator(".count")).to_contain_text("9")
        expect(sign.locator(".mode")).to_contain_text("simulated time 10:00")
        self.done("first photo: 9 spaces", ("sign", sign))

        staff.goto("/operator/vision")
        row = staff.locator(".files li", has_text="Clip,")
        if row.count() == 0:  # Reset keeps added files
            staff.get_by_label("File, up to").set_input_files(self.clip)
            staff.get_by_label("Type", exact=True).select_option("clip")
            staff.get_by_label("Real time it was taken").fill("2026-12-26T09:59:45")
            press(staff, "Add file")
        row.get_by_role("button", name="Check").click()
        expect(row).to_contain_text("checked", timeout=20000)
        self.done("clip added and checked", ("operator", staff))

        for step in (2, 3, 4):
            self.next(step)
        expect(sign.locator(".count")).to_contain_text("2")
        self.done("three more photos: 2 spaces")

        one.goto("/scan")
        one.get_by_label("Or type the car park code").fill("demo-lot")
        one.get_by_role("button", name="Open", exact=True).click()
        one.wait_for_url("**/f/demo-lot")
        two.goto("/")
        press(two, "Search availability")
        two.wait_for_url("**/f/demo-lot*")
        one.screenshot(path=self.pictures / "phone.png", full_page=True)
        one.locator('.map [data-bay="A05"]').click()
        one.get_by_label("How many minutes").fill("15")
        one.locator("[data-hold]").click()
        expect(one.locator(".held .bay")).to_have_text("A05")
        self.done("first phone chooses A05 on the map", ("held", one))
        code = one.locator(".ticket .code").inner_text()
        one.get_by_role("link", name="Navigate to").click()
        expect(one.locator(".steps")).to_contain_text("A05")
        self.done("route to A05", ("route", one))
        staff.goto("/operator/check")
        staff.get_by_label("Pass code").fill(code)
        press(staff, "Check code")
        expect(staff.locator("[data-result] h2")).to_have_text("Valid pass")
        self.done("staff check the pass", ("check", staff))
        press(two, "Hold a space")
        expect(two.locator(".held .bay")).to_have_text("B05")
        late = self.contexts[1].new_page()  # a third visitor with nothing left
        late.goto("/f/demo-lot")
        expect(late.locator("main")).to_contain_text("Full")
        late.close()
        press(two, "Cancel")
        self.done("second phone gets B05, a third sees Full")

        one.goto("/me")
        press(one, "I have parked in A05")
        expect(one.locator("main")).to_contain_text("10:30")
        self.next(5)
        one.goto("/me")
        expect(one.locator(".badge").first).to_have_text("Ending soon")
        self.done("arrival, then 10 minutes before the end", ("ending-soon", one))
        press(one, "Extend")
        expect(one.locator(".badge").first).to_have_text("In use")
        self.done("extended")

        self.next(6)
        expect(sign.locator("footer")).to_contain_text("Latest update failed")
        self.done("camera moved: update failed", ("failed", sign))
        self.next(7)
        expect(sign.locator(".count")).to_contain_text("1")
        self.done("recovered: 1 space")

        one.goto("/me")
        one.get_by_text("Leave now").click()
        press(one, "Yes, I am leaving")
        assert self.badge("A05") == "Waiting for new image", self.badge("A05")
        self.next(8)
        seen = self.badge("A05")
        self.next(9)
        assert (seen, self.badge("A05")) == ("Occupied", "Available")
        self.done("left: free only after a photo shows it empty")

        self.contexts[1].set_offline(True)
        sign.evaluate("window.dispatchEvent(new Event('offline'))")
        expect(sign.locator("#offline")).to_be_visible()
        self.contexts[1].set_offline(False)
        self.done("connection lost is shown")
        times, self.times = self.times, []
        return times


def main(phrase: Path, clip: Path, pictures: Path) -> int:
    pictures.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as play:
        browser = play.chromium.launch(channel="msedge")
        show = Show(browser, phrase.read_text(encoding="utf-8").strip(), clip, pictures)
        runs = []
        for number in (1, 2):
            show.began = time.perf_counter()
            steps = show.play()
            total = round(sum(t for _, t in steps), 1)
            runs.append({"run": number, "seconds": total, "steps": steps})
        browser.close()
    print(json.dumps(runs, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(*(Path(a) for a in sys.argv[1:4])))
