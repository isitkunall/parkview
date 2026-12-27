# Khaali: website redesign plan

> **For agentic workers:** REQUIRED SUB-SKILL: use superpowers:executing-plans (or superpowers:subagent-driven-development) to carry out this plan task by task. Steps use checkboxes.

**Goal:** turn the working parking system into a website that visitors enjoy using: find a car park, pick a bay on a real map, hold it, get a pass and follow the route.

**Architecture:** keep the Python service, database, detection and booking rules. Replace every page. Four separate looks (website, driver, entrance display, operator) share one design system and one map. The server still decides everything; scripts only add interaction.

**Tech stack:** Python 3.12, Flask/Jinja, SQLite, OpenCV, modern CSS, small JavaScript modules, SVG, GSAP 3.15.1 and the Overpass typeface, both stored in the project.

**Brief:** the user's master prompt of 27 December 2026, sections 1 to 20.
**Status:** approved on 2026-12-27. Progress is in [log.md](log.md).

## 1. What is wrong today

I read the code, not only the documents.

|Your complaint|Real cause|Severity|Fixed in|
|---|---|---|---|
|QR code missing|`public_base_url` is empty in the installed `config.toml`. The sign then hides the QR and says nothing|Critical|079|
|Phone cannot connect|The server listens on `127.0.0.1` only. The old guide also moves the operator page onto the Wi-Fi|Critical|079|
|Page very narrow|`main { max-width: 640px }` applies to every visitor page, also on a 1920 px screen|High|080|
|Tiny map|Height is capped at 480 px. Bays are drawn as 2.5 × 2.5 squares, not car shapes|High|081|
|Cannot choose a bay|The map is a plain picture. The booking call accepts no bay, so the server always chooses|High|081, 082|
|No homepage|`/` is a list of car parks and a service status|High|090|
|Looks like basic HTML|68 lines of CSS, system font, one layout for all pages, no pictures, no motion|High|080|
|No booking pass or staff check|Never designed. The booking page shows only the bay and buttons|High|084, 087|
|Weak navigation|A line on the small map and two sentences|High|085|
|Computer vision is invisible|Results exist, but no page shows the outlines on the photo|High|088|
|Operator page is one long list|All tools for all car parks are on one page|Medium|088|
|Others' held bays and yours are both blue|One colour for two meanings|Medium|081|

**Not the cause:** files are loading, and the installed copy is the latest release. The tests passed because they check rules, contrast and overflow. No test asks whether the page is good.

**Why it happened:** the approved design asked for a small, plain interface. That was my design decision, and it was too modest for this project.

## 2. What the reference sites teach

|Seen on|Useful idea|How we use it|
|---|---|---|
|[ParkingPro booking form](https://parkingpro.eu/en/bookingform)|Four named steps; cards, list and map views; filters|Bay → Time → Review → Pass, with the map always visible|
|[ParkingPro Floorplanner](https://parkingpro.eu/en/floorplanner-pro)|Exact plan of levels, rows and lanes; click an item and its bay lights up; zoom|Map and list select the same bay|
|[ParkingPro QR](https://parkingpro.eu/en/parkingpro-qr)|Every booking becomes a QR; staff scan it and the booking opens|Personal pass and staff check|
|[ParkingPro check-in](https://parkingpro.eu/en/self-service-check-in)|QR **or** a typed reference|Typed code as the fallback|
|[SpotHero](https://spothero.com/faq)|Reserve, then follow the pass on arrival. No account needed for checkout|Pass holds the route and next action|
|Your four screenshots|Bold headline with a real car park and a phone; layered ticket; search bar in the hero; seat-style bay picker|Hero, pass and bay picker|

**Limits:** these are public pages. How ParkingPro works inside is unknown. I read JustPark, ParkMobile and Park+ only through search results, and found nothing useful on Parkopedia. Your message had four reference pictures and no screenshots of our own site, so I used the ones in `docs/images`.

**We will not copy:** logos, text, pictures, "real-time" claims, prices, ratings or customer numbers.

## 3. Product direction

**Name: Khaali.** It means "empty" in Hindi and Kannada. One web search found no parking company with this name. That is not a trademark check. The registered project title stays in the footer, About page and documents.

**The one memorable moment.** The homepage opens on the real camera photo. Bay outlines draw themselves over the real cars. Then the photo's bays move and straighten into the top-down map, already coloured with the result. A car follows the lane into an empty bay. It explains the whole project in five seconds, and it uses our real photo, outlines and results.

```
Desktop homepage                                  Phone, after the QR scan
+------------------------------------------+     +------------------+
| Khaali   Find parking  How it works  ... |     | B7 Demo   10:15  |
|                                          |     | 2 spaces         |
| Know which bay      +------------------+ |     | +--------------+ |
| is empty before     | photo -> map     | |     | |  map, fills  | |
| you drive in.       | (the moment)     | |     | |  the width   | |
|                     +------------------+ |     | +--------------+ |
| [Where? | When? | How long? | Find    ]  |     | A05  1 h  [Hold] |
+------------------------------------------+     +-- bottom sheet --+
```

**Type:** Overpass only, in several weights. It comes from the lettering used on road signs, so it suits the subject. Open licence.

**Colour**

|Name|Value|Use|
|---|---|---|
|Asphalt|`#2A3138`|Map ground, hero, display|
|Paint|`#F6F7F4`|Pages, bay lines|
|Marking yellow|`#FFD21F`|Main buttons and road markings. Never a bay state|
|Ink|`#161B1F`|Text|

|Bay state|Colour|Always shown with|
|---|---|---|
|Available|`#0A7348`|Tick, "Available"|
|Occupied or in use|`#BE2A1E`|Car drawn from above|
|Ending soon|`#FF9524`|Car and hourglass|
|Yours|`#1554B8`|Solid ring and pin|
|Selected by you|`#7436B5`|Moving dashed ring and tick|
|Closed, too old, unsure, waiting, held by others|`#5F6A70`|A different icon, pattern and word for each|

Measured text contrast is 5.2 or more in every state. Blue and purple have equal brightness, so the ring style must tell them apart.

**If two states apply,** the first one wins: yours → selected → closed → held by others → overdue → ending soon → in use → too old → waiting → occupied → unsure → available.

**Motion:** one automatic scene on the homepage. Everywhere else, motion only answers an action: bay selected, pass issued, route drawn. Reduced-motion users see the finished picture.

**Pages**

|Audience|Address|
|---|---|
|Website|`/`, `/find`, `/how-it-works`, `/impact`, `/help`, `/about`|
|Driver|`/f/<site>` (map and booking), `/f/<site>/request`, `/me`, `/me/route`, `/pass/<code>`|
|Entrance|`/f/<site>/sign`|
|Operator|`/operator`, `/operator/vision`, `/operator/bookings`, `/operator/check`, `/operator/phone`|

The QR opens `/f/<site>` directly, so drivers skip the marketing pages. All old addresses keep working.

## 4. Technical decisions

|Choice|Why|Rejected|
|---|---|---|
|Keep server pages; add JavaScript modules|This laptop has no Node.js. No build step means less can fail before the viva. Forms still work without scripts|React and Vite: a second build system for ten pages|
|SVG map|Sharp when zoomed, works with keyboard and screen readers, styled by CSS|Canvas: needs a second accessible version|
|A drawing file beside the layout|Bays can look real without changing detection outlines, distances or study results|Editing the approved layout|
|GSAP, saved in the project|Good timelines; the [licence](https://gsap.com/community/standard-license/) allows this use at no charge|Loading from the internet: fails offline|
|Server answers on two addresses|Tested on this laptop: works. The operator page stays on the laptop only|Opening the operator page to the Wi-Fi|
|QR check with the laptop webcam and OpenCV|No new package. In a simulation it read 16 of 18 images. The typed code covers the rest|Scanning on a phone: browsers block the camera on plain http|

**Downloads** (you allowed these): Git (GPL-2.0, through winget), GSAP 3.15.1, Overpass 6.0.1, and a few openly licensed photos if they improve a page. Each gets a line in `docs/credits.md` with source and licence. Nothing paid.

## Global constraints

- No Raspberry Pi, native app, payment, compulsory account or live video analysis. Images are checked every 5 or 10 minutes.
- Works fully offline. No page loads anything from another server.
- Time alone never makes a bay green. Unsure bays are never offered.
- Without a hold, guide to a zone only (D-013). With a hold, name the bay.
- Hold 5 minutes. Stay 15 to 240 minutes, up to 360 with extensions. A visit request is not a reservation.
- No invented ratings, customers, CO₂ savings or mall connections. Real malls are marked "Not connected".
- Works at 320 px. Buttons at least 44 px. Text contrast at least 4.5. Keyboard and reduced motion supported.
- Detection settings `def4b7ff7e77` do not change.
- No existing acceptance rule is loosened. Tests that name old labels change only with the page they describe.

## Review focus

Most likely problems that the brief does not mention. Each has a test in the task shown.

1. The Wi-Fi address changes when the hotspot restarts: the operator page must warn, and the sign must not show a dead QR (079).
2. The chosen bay is taken while the visitor sets the time: say so, keep the time, never swap silently (082, 083).
3. The page reloads while a visitor is choosing: the choice stays (083).
4. A pass is scanned twice, or after "This bay is taken" moved the visitor (084, 087).
5. The visitor clears cookies or opens the pass on another phone: show no private data and explain what to do (084).

## 5. Files

|File|Job|
|---|---|
|`parking/network.py`|Wi-Fi address, listening addresses, connection checks|
|`parking/scene.py`, `layouts/demo-lot.scene.json`|Drawing of the car park and its checks|
|`parking/passes.py`, `migrations/002_pass_check.sql`|Pass codes and staff checks|
|`parking/site.py`, `parking/data/places.json`, `parking/data/study.json`|Website pages, Bengaluru places, measured results|
|`templates/{website,driver,entrance,operator}/`, `templates/parts/`|Pages by audience, shared pieces|
|`static/css/{tokens,parts,website,driver,entrance,operator}.css`|Design system|
|`static/js/{fresh,map,booking,route,hero,scan}.js`|One job each. `fresh.js` keeps today's rules for hiding old data|
|`static/vendor/`, `static/fonts/`, `static/img/`|Saved copies, with licences|

## 6. Tasks

IDs continue the kit as phase **P10**. Every task ends the same way: its tests and the affected old tests pass, I look at the page at the sizes in task 094, I write `evidence/<ID>.md`, update the tracker, and commit in Git.

### Stage A: foundation

#### 078 Safety copy and decisions
**Files:** `docs/decisions.md`, `control/*`, `scripts/upgrade.ps1`
- [ ] Zip the project, and `config.toml` and `data` from `C:\b7`, into a dated backup folder. Restore it once elsewhere to prove it works.
- [ ] Install Git. Make a local repository and a first commit. Check that `config.toml`, `data`, `media` and `release` are not in it. No remote.
- [ ] Record D-015 (redesign, name, looks), D-016 (visitor chooses the bay), D-017 (pass and staff check), D-018 (two addresses, operator on the laptop only). Add tasks 078–096.
- [ ] Run the full suite. Expected: 319 passed.

#### 079 QR code and phone connection
**Files:** `network.py`, `config.py`, `__main__.py`, `web.py`, `operator/phone.html`; **test** `tests/test_network.py`
**Produces:** `wifi_addresses() -> list[str]`; `listen_on(config) -> str`; `phone_status(config) -> PhoneStatus(ok: bool, link: str | None, problem: str | None, fix: str | None)`; command `python -m parking phone`
- [ ] Failing tests: `test_listens_on_laptop_and_wifi`; `test_operator_pages_refused_on_wifi_address` (403 for every `/operator` and `/api/operator` address); `test_changed_wifi_address_is_reported` (`ok is False`, `fix` names the new address); `test_sign_without_link_explains` (page contains "Phone link is not set up"); `test_qr_never_contains_localhost`
- [ ] `phone` finds the Wi-Fi address, shows it, and after a yes writes `public_base_url` and `allowed_hosts`. It keeps every other setting and saves the old file first.
- [ ] The operator page checks the link live and shows the exact fix, including the Windows Firewall step for private networks.
- [ ] Decode the QR from a screenshot of the sign. It must equal the link.

#### 080 Design system
**Files:** `tokens.css`, `parts.css`, base templates, fonts, `parts/icons.html`; **test** `tests/test_design.py`
- [ ] Tokens from section 3, type scale 16/18/22/28/40/64, spacing in steps of 4, four base templates, header with a mobile menu, buttons, fields, time picker, notices, sheet, empty state. Icons are drawn for this project.
- [ ] Tests: `test_state_colours_have_contrast` (≥ 4.5 for each pair in section 3); `test_no_page_uses_another_server` (every `src`, `href` and `url()` is local, except ordinary links)
- [ ] Rebuild error, login and "nothing here" pages with it.

#### 081 The map
**Files:** `scene.py`, `demo-lot.scene.json`, `sample-two.scene.json`, `parts/map.html`, `map.js`; **test** `tests/test_scene.py`
**Produces:** `load_scene(facility: str) -> Scene`; `draw(scene, site, statuses, route=None, own=None) -> dict`
- [ ] Draw the car park from its real photo: long bays with yellow lines, planted divider in the middle, two aisles, entrance, exit, kerbs, lane arrows, cars seen from above. Pedestrian areas only where the photo shows them.
- [ ] Tests: `test_scene_has_exactly_the_layout_bays`; `test_turns_match_the_layout` (every route gives the same left and right as the approved layout); `test_route_stays_on_lanes` (no route segment crosses a bay or a planted area); `test_missing_scene_uses_plain_drawing`
- [ ] Each bay is a real control: mouse, touch and keyboard. Hover shows details; arrow keys move to the next bay. Zoom, pan and reset. The list selects the same bay.
- [ ] A state change after a new image fades. Nothing moves by itself.

**Checkpoint 1:** pictures of the map and components for you to look at. I continue unless you object.

### Stage B: the driver's journey

#### 082 Choosing a bay
**Files:** `bookings.py`, `visit.py`, `docs/api.md`; **test** `tests/test_bookings.py`
**Produces:** `hold(con, visitor, facility, stay, now, seen=None, bay: str | None = None)`
- [ ] Tests: `test_chosen_bay_is_held`; `test_taken_bay_is_refused_not_swapped` (409 `bay_taken`, no booking saved); `test_uncertain_old_closed_bays_refused`; `test_unknown_bay_is_404`; `test_twenty_visitors_one_chosen_bay` (one 201, nineteen 409); `test_same_key_other_bay_is_refused`
- [ ] No bay given: nearest bay, exactly as today.

#### 083 Car park and booking page
**Files:** `driver/facility.html`, `driver/request.html`, `booking.js`, `driver.css`; **test** `tests/test_journey.py`
- [ ] Desktop: map on about two thirds, booking panel beside it. Phone: full-width map with a bottom sheet.
- [ ] Steps: bay (or "Choose for me") → time (30 min, 1 h, 2 h, 4 h or own value) → review → hold. The review says "Held for 5 minutes. Another car can still park there."
- [ ] "Park now" and "Plan a visit" sit together. Planning always says "Request, not a reservation".
- [ ] Tests: `test_book_from_map`, `test_book_without_scripts`, `test_choice_survives_refresh`, `test_taken_bay_keeps_the_time`, `test_old_image_disables_choice`

#### 084 Digital pass
**Files:** `passes.py`, `002_pass_check.sql`, `driver/pass.html`; **test** `tests/test_passes.py`
**Produces:** `pass_code(secret: str, allocation: str) -> str` (8 characters, shown `K7QM-2XWP`, no look-alike letters); `find_pass(con, secret, code, now) -> PassResult(state, allocation)`; `state` is `valid`, `already_checked`, `expired`, `cancelled`, `moved`, `ended` or `unknown`
- [ ] Table `pass_check(allocation_id PRIMARY KEY, first_checked_ms)`. The migration keeps all existing rows.
- [ ] Pass shows reference, car park, zone, bay, stay, status, hold end, QR and a route button. It opens like a ticket, once.
- [ ] Tests: one per state; `test_pass_link_on_another_phone_shows_no_booking`; `test_pass_code_cannot_change_a_booking`; `test_guessing_codes_is_slowed` (429); `test_migration_keeps_bookings`

#### 085 Route page
**Files:** `driver/route.html`, `route.js`; **test** `tests/test_route_page.py`
- [ ] Large map from entrance to bay: line draws once, arrows, pin, two or three written steps. "Show again", "I have parked", "This bay is taken".
- [ ] Always says "Drawn guide. It does not follow your car."
- [ ] Tests: `test_steps_match_drawn_path`; `test_taken_bay_gives_new_route_from_here`; `test_route_readable_offline_after_loading`; `test_reduced_motion_shows_full_line`

#### 086 My booking
**Files:** `driver/mine.html`; **test** `tests/test_journey.py`
- [ ] One clear next action for each state: held, in use, ending soon, overdue, ended, requested. Extend with quick choices. Leaving asks once.
- [ ] In replay show the end time, not a countdown, because replay time stands still (D-012).

**Checkpoint 2:** the whole phone journey in pictures.

### Stage C: entrance and staff

#### 087 Staff pass check
**Files:** `operator/check.html`, `scan.js`, `operate.py`; **test** `tests/test_check.py`
- [ ] Laptop camera, picture upload or typed code. Camera pictures are read in memory and never saved.
- [ ] Clear result for all seven states, with the bay and what to do. The first valid check is recorded; a second says "Already checked at 10:12".
- [ ] Tests: `test_scan_with_simulated_camera`; `test_no_camera_shows_typed_code`; `test_only_operator_can_check`; `test_picture_is_not_kept`

#### 088 Operator workspace
**Files:** `operator/*.html`, `operator.css`, `operate.py`; **test** `tests/test_operator_pages.py`
- [ ] **Overview:** replay controls, count, map, last check, system health.
- [ ] **Vision:** photo with the ten outlines coloured by result, score per bay, comparison with the previous image, and the map beside it. Upload and history. Outlines are SVG over the stored preview.
- [ ] **Bookings**, **Pass check** and **Phone link**. Closing a bay happens by clicking it on the map.
- [ ] Tests: every old operator action still works; `test_outline_result_equals_saved_result`

#### 089 Entrance display
**Files:** `entrance/sign.html`, `entrance.css`
- [ ] Count, zone arrows, small live map, large QR with typed address, image time. Readable layouts for full, unsure, too old, closed and failed update. Full-screen button.
- [ ] Without a phone link it says what the operator must do, and the arrows still guide drivers.
- [ ] Check at 1366 × 768, 1920 × 1080 and 1280 × 720 (projector). Nothing scrolls.

**Checkpoint 3:** display and vision pages.

### Stage D: the website

#### 090 Homepage
**Files:** `site.py`, `website/home.html`, `hero.js`, `website.css`; **test** `tests/test_website.py`
- [ ] Hero from section 3 with the booking bar inside it. The photo, outlines and states come from one real stored check, labelled "Real camera photo, PKLot dataset".
- [ ] Below it: the demo car park with its current count, how a visit works in four steps, how the camera decides, one honest result, project footer.
- [ ] Tests: `test_booking_bar_leads_to_car_park`; `test_hero_states_equal_stored_result`; `test_home_works_without_scripts`; `test_hero_stops_when_hidden`

#### 091 Find parking
**Files:** `website/find.html`, `places.json`
- [ ] Search by Bengaluru area. Results show the demo car parks first, marked "Demonstration".
- [ ] Galleria, Phoenix Mall of Asia and Orion appear as places only: "Not connected. No availability." A simple local map shows their real positions, with OpenStreetMap credit. The demo car park has no pin, because it has no Bengaluru address.
- [ ] Filters: spaces now, planned visits. Tests: `test_malls_never_show_availability`; `test_unknown_area_suggests_demo`

#### 092 Impact, how it works, help and about
**Files:** `website/*.html`, `study.json`, `scripts/study_data.py`
- [ ] Impact labels each number as measured, simulated or estimated. It shows the zero median saving and makes no CO₂ claim. A visitor can compare the guided and unguided route on the map.
- [ ] How it works shows detection on a real photo, including the weak sunny day.
- [ ] Test: `test_study_numbers_equal_evidence` (rebuilt from `evidence/data`)

### Stage E: proof and release

#### 093 Visual review
- [ ] Look at every page beside your four references. Write down each weakness and fix it. At least two full rounds, and more if any page still looks like a college form.
- [ ] Check motion: smooth on this laptop, no processor use when idle, correct with reduced motion.

#### 094 Full testing
- [ ] Screens at 1920 × 1080, 1366 × 768, 768 × 1024, 390 × 844, 360 × 800 and 320 px. Every state, light and slow network, keyboard only, double text size.
- [ ] All 20 journeys in section 20 of the brief, each with a pass or an honest "needs a real phone".
- [ ] Full suite, speed targets from `docs/metrics.md`, access checks, known-vulnerability check, offline run.

#### 095 Release and guides
**Files:** `scripts/package.py`, `scripts/upgrade.ps1`, README, `docs/{manual,demo,phone-setup,credits,INDEX}.md`
- [ ] Version 2.0 zip with its own candidate ID, shown on the About and operator pages, so you can tell it from the old one.
- [ ] `upgrade.ps1` backs up, installs beside the old version, copies settings and data, runs the migration, and can go back. Test it on a copy of your `C:\b7`.
- [ ] Screenshots, new demo script, before-and-after table, feature checklist.

#### 096 Gate
- [ ] Answer the ten questions at the end of your brief with evidence. Update `control/AUDIT.md`. Then the team does 074 (real rehearsal), and 077 can close.

## 7. Where I will not follow the brief literally

|Brief|What I will do|Why|
|---|---|---|
|Floor plan like a large mall|Ten bays, drawn large and in detail|The camera covers ten. More would be invented|
|Animated availability|Changes only when a new image arrives|Anything else would look like live data|
|Scan passes with a phone|Laptop camera or typed code|Phone browsers block the camera on plain http|
|Mall discovery|Real places, clearly not connected|No mall has agreed|
|Confirmed future bookings|Requests that are checked on arrival|There is no gate to protect a bay|

## 8. Risks

|Risk|Answer|
|---|---|
|Too much work before the viva|Stages A to C are the core. If time is short, cut 091 and 092 first|
|College Wi-Fi blocks phones|Use your own hotspot. Task 079 checks it|
|New pages break booking rules|Rules stay in the server. Old rule tests run after every task|
|Animation is slow on the projector laptop|Finished picture shows at once if frames drop|
|A real phone behaves differently|Only your phones can prove this. It stays "not verified" until 074|

**Needed from the team before 096:** two phones, a projector, and someone to try the site without help.
