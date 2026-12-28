# Decision records

Reasoning and open questions. Status and approval live in [control/DECISIONS.md](../control/DECISIONS.md). Conflict IDs refer to [INDEX.md](INDEX.md).

D-001 and D-007 to D-010 were approved with design R1 on 2026-12-26. D-002 to D-006 are still open.

## D-001 • Design baseline
- **Status:** Approved 2026-12-26 for revision R1, fingerprint `54fcca0d0f6e`.
- **Blocks:** all implementation from 021.

## D-002 • Replace the Raspberry Pi
- **Team decision:** final. On 2026-12-26 the project user said: "make sure raspberry pi is not used in processing of image". The laptop does all image analysis. A test fails if Raspberry Pi code is added.
- **Still open:** a real reply from the faculty guide on whether this is acceptable for marks.
- **Why it matters:** slide 8 names the Pi in the given Topic 38 statement (C-01). The team has excluded it.
- **Proposed:** laptop runs the analysis; an ESP32-CAM takes and sends periodic stills.
- **Alternatives:** keep the Pi (conflicts with RC-1); laptop only (loses the ESP32 role, RC-3).
- **Also covers:** batches instead of live video (C-02) and a projector as the entry display (C-04).
- **If refused:** stop and run a scope change review using control/RECOVERY.md. Tasks 007, 010, 011, 041 and 042 are affected first.

**Draft question for the guide (not sent):**

> Dear Sir, our Topic 38 statement specifies a Raspberry Pi processing a fixed camera feed. We would like to use an ESP32-CAM to capture periodic still images and a laptop to analyse them, because this keeps a working hardware part while letting us compare detection methods and test with recorded images. The system would update every 5–10 minutes instead of using live video, and a laptop monitor or projector would act as the entry display. The title, the vacant-slot detection goal and the emissions study would stay the same. Are these changes acceptable for our evaluation, or is the Raspberry Pi compulsory?

## D-003 • ESP32 board and physical test
- **Status:** Open. Owner to be named by the team.
- **Needed:** do we have a board, and which exact model? If not, who buys it and by when?
- **Until then:** hardware is unverified. Task 042 can stay OPEN-HW for a software-only result. Replay never counts as a physical test.

## D-004 • Media source and rights
- **Status:** Open. Owner to be named by the team.
- **Needed:** a location, written permission to film, and a way to avoid or mask faces and number plates.
- **Alternative:** a public dataset such as PKLot, listed on slide 12. Its licence, and whether it suits our fixed view, must be checked first.
- **Until then:** no real accuracy can be reported. Synthetic images may test logic only (task 028).
- **Timing:** required at 028, but permission can take time, so begin asking during design.

## D-011 • PKLot photos for detection work
- **Status:** Approved 2026-12-26. The project user chose "Download PKLot".
- **Choice:** use real photos from PKLot, camera UFPR05, for tasks 028 to 035. Dataset spaces 1–5 become A01–A05 and 11–15 become B01–B05.
- **Why this camera:** two rows back to back with an aisle on each side, the same shape as `demo-lot`.
- **How days are chosen, fixed before any result:** a session is one whole date. A date is rainy with at least 20 rainy photos, and sunny or cloudy only if all its photos are. For each type, the first usable date is for calibration and the last is unseen. A usable date has at least 20 fully labelled photos, at least 30 vacant and 30 occupied labels, and outlines within 8 px of the usual ones.
- **Rule changed once, 2026-12-27:** the first rule needed one weather type all day. No rainy day passed, because rain never lasted a whole day. The change used only photo and label counts. No detection had been run.
- **Limits:** a car park in Brazil, not Bengaluru. Labels are the dataset's own; two of us did not label them again. Photos only, so clips (031) still need a recording.
- **Reporting:** always call these "PKLot results". Never mix them with our own footage. D-004 stays open for that.
- **Credit:** Almeida, Oliveira, Britto, Silva and Koerich, "PKLot – A robust dataset for parking lot classification", Expert Systems with Applications, 2015. CC BY 4.0.
- **Alternative:** wait for our own footage. That gives the stronger result and can still be added.

## D-005 • Small detection trial before approval
- **Status:** Open. Team choice.
- **Issue:** targets are set at 005 but the first classifier is built at 032 (C-09).
- **Option A, current rule:** no early code. Label the 005 targets provisional and revise them through a decision record after the pilot.
- **Option B:** the team approves one disposable trial on a few permitted images, kept out of the product code and the held-out test set.
- **Proposed:** A by default. Choose B only if permitted images are available early.

## D-006 • Study setting
- **Status:** Open. Informed by task 002, settled by 010 and 012.
- **Issue:** the slides describe an outdoor lot; the brief looks at malls (C-06).
- **Input from 002:** The Galleria Mall, Yelahanka is proposed as the study context. Its parking is poorly documented and needs a visit. See [local.md](local.md) section 6.
- **Proposed:** a mall as the user story, and any permitted small parking area with a clear fixed view as the test site. Never present the test layout as a real mall plan.

## D-007 • Software stack
- **Status:** Approved with R1.
- **Choice:** Flask with server-rendered pages, waitress, OpenCV, SQLite. Web and worker run separately.
- **Alternative:** FastAPI with a separate JavaScript front end. More parts for the same result.
- **Affects:** 021–027 and all later software. **Check:** versions install together in 021.

## D-008 • Timing and reservation rules
- **Status:** Approved with R1.
- **Choice:** 5-minute interval, 7-minute limit, 5-minute hold, pending requests, recheck after every release, cancellation or expiry.
- **Alternatives:** 10-minute interval by default (older information); guaranteed bookings (impossible without a gate).
- **Affects:** 036–039, 050–057, 061. The 10-minute comparison in 061 may change the interval.

## D-009 • Detection method
- **Status:** Approved with R1.
- **Choice:** OpenCV baseline first, YOLOX-S fallback on a measured trigger.
- **Alternatives:** Ultralytics YOLO (AGPL-3.0 licence); training our own model (no data).
- **Affects:** 032–034, 060.
- **Pilot result, 2026-12-27:** baseline kept, fallback not triggered. Contrast correction was dropped because it made calibration results worse. See [pilot.md](pilot.md).

## D-010 • Two-aisle layout
- **Status:** Approved with R1.
- **Choice:** 10 bays in two back-to-back rows with one aisle each.
- **Why:** with one aisle, guidance to the nearest bay saves no distance.
- **Risk:** the back row may be partly hidden, so the camera must be high.
- **Affects:** 028, 029, 040, 062.

## D-012 • Small booking rules R1 did not state
- **Status:** Recorded 2026-12-27 under the user's general approval. The team should read it.
- **Choice:**
  1. A late extension must end in the future. Otherwise it is refused with the minutes needed.
  2. Moves after "This bay is taken" count towards the six holds an hour, so nobody can block every bay by false reports.
  3. The private code is worked out from the request ID and the secret key. It is never stored, and a lost reply can be repeated.
  4. Replay shows the hold's end time but no countdown, because replay time stands still between snapshots.
- **Alternatives:** count extensions from now (changes what "add 15" means); no limit on moves; store the code (weaker).
- **Affects:** 050, 051, 053, 055, 057. No endpoint or table changed.

## D-013 • Zone guidance and the 5-minute interval
- **Status:** Applied 2026-12-27. The rule was approved with R1 (PRD section 7), and the user gave a general approval. The team should read it.
- **Evidence:** 62 of 262 drivers (23.7%) sent to an exact bay found it taken. The limit is 10%. See [evaluation.md](evaluation.md).
- **Choice:**
  1. Without a hold, the phone names only the zone and says to take the first empty bay. The entrance sign already did this.
  2. With a hold, the exact bay is still named, because a hold belongs to one bay. The page says another car can still park there.
  3. The interval stays at 5 minutes.
- **Alternatives:** keep exact bays (breaks the rule); change detection settings after seeing the unseen days (not allowed); close A01 (chosen from unseen results, so not honest).
- **Still true:** zone guidance fails 18.3% of the time in the same test. It reduces the problem and does not remove it.
- **Affects:** 040, 047, 049, screens.md section 2. The route API is unchanged. Affected tests were run again.

## D-014 • Status lines in the design documents
- **Status:** Recorded 2026-12-27.
- **Choice:** the approved documents still said "not approved" or "the app does not exist yet". Only these status lines were changed. Rules, limits and contracts are the same. The only change of content is screens.md section 2, under D-013.
- **Effect:** the R1 fingerprint `54fcca0d0f6e` describes the text as it was approved, not today's files.

## D-015 • Website redesign, name and looks
- **Status:** Approved by the user on 2026-12-27 ("Start building"), after reading [redesign/plan.md](redesign/plan.md).
- **Choice:**
  1. Every page is replaced. Detection, database and booking rules stay.
  2. The website is called **Khaali** ("empty" in Hindi and Kannada). The registered project title stays in the footer, About page and documents.
  3. One typeface (Overpass), GSAP for motion, and SVG maps. All are stored in the project, so pages work offline.
  4. No build tool. Pages still work without scripts.
- **Alternatives:** keep the plain pages (rejected by the user); React with a build step (this laptop has no Node.js, and it adds a second system).
- **Risk:** the name was checked with one web search. That is not a trademark check.
- **Affects:** 052 to 060, 074, 077, and tests that name old labels. Reopens nothing in vision or data.

## D-016 • The visitor chooses the bay
- **Status:** Approved with D-015.
- **Before:** the server always chose the nearest bay.
- **Choice:** a visitor may name one bay. The server holds it only if it can be offered at that moment. If not, it answers `bay_taken` and holds nothing. It never swaps the bay silently. With no bay named, the old rule applies.
- **Why:** people expect to choose, and the map makes the choice clear.
- **Risk:** a chosen bay may be farther than the nearest. The page shows the nearest one as the suggestion.
- **D-013 stays:** the page gives directions to a bay only after a hold.
- **Affects:** api.md, allocation.md, 051, 055, 082.

## D-017 • Booking pass and staff check
- **Status:** Approved with D-015.
- **Choice:**
  1. Every booking gets a code of 8 characters, worked out from the booking ID and the secret key. It is not stored.
  2. The QR holds a link with this code only. Anyone else who opens it sees "This is a parking pass" and no booking details.
  3. Staff check it on the laptop: webcam, picture or typed code. The first valid check time is stored in `pass_check`. Pictures are never stored.
  4. A pass gives no right to change a booking.
- **Alternatives:** put details in the QR (exposes them); scan on a phone (browsers block the camera on plain http).
- **Risk:** there is no gate, so a pass proves a booking and does not protect a bay.
- **Affects:** schema.md, api.md, privacy.md, 084, 087.

## D-018 • Two addresses, operator on the laptop only
- **Status:** Approved with D-015.
- **Choice:** when a phone link is set, the service answers on the laptop's own address and on its Wi-Fi address. Every operator page and call is refused on the Wi-Fi address.
- **Why:** the old guide moved everything, including the operator login, onto the Wi-Fi.
- **Still true:** the Wi-Fi link is plain http. Use a private hotspot for the demonstration.
- **Affects:** security.md, manual.md, 079, 095.

## D-019 • Version 3: Concept A in the real website
- **Status:** Approved by the user on 2026-12-27, who chose Concept A and ordered the full build.
- **Choice:**
  1. New look on every page: black, ivory and gold, a real garage photo, wide bold type (Archivo). Status colours appear only on the map. This replaces the look of D-015.
  2. A search strip under the opening picture: car park, date, time and stay. Now opens the map. A later time, up to 24 hours ahead, opens the advance request.
  3. The camera photo with outlines moved from the homepage to the new Technology page, which also takes over the Impact page. `/impact` leads there.
  4. The car park drawing is turned: cars drive from left to right. Bays, lanes, distances and routes in the layout did not change.
  5. The map marks the nearest bay that can be offered. This is only a suggestion. It holds nothing, and D-016 still applies.
  6. A public scanner at `/scan` reads entrance codes. Pictures are read in the browser and never sent. The server accepts only its own car park links and names.
  7. Staff can confirm a check-in from the pass check. It uses the same rules as the visitor's "I have parked", works once, and is written to the audit list.
  8. GSAP was removed. Motion uses CSS and small scripts.
- **Alternatives:** Concept B as the whole design (the user chose A, with parts of B); scanning on the server (would send pictures from a visitor's camera).
- **Risk:** at check-in staff confirm that the car is let in, not that it stands in the bay. A photo still decides if a bay is empty.
- **Tests changed:** the ones that named the old homepage outlines, the old driving direction, old labels and old colours. Each still checks the same rule. No limit was made weaker.
- **Affects:** design.md, screens.md, api.md, manual.md, phone-setup.md, credits.md, 097 to 101. Nothing in detection, database or booking rules.

## D-020 • The product name is BaySense
- **Status:** Approved by the user on 2026-12-27 as the final name. It replaces "Khaali" from D-015.
- **Choice:**
  1. BaySense in the logo, page titles, pass, messages, guides and package name. The registered project title stays in the footer, About page and documents.
  2. The words demo, sample, trial and prototype are gone from the pages for visitors. Every page still says **"Stored photos, simulated time"**, because the data is not live.
  3. The car park is called "B7 Car Park" and its code is `b7-lot`. Migration 003 moves all stored rows. The program makes a copy of the database first.
- **Not changed:** evidence, the redesign plan and earlier decisions. They are dated records and keep the names used then. The staff pages keep the word Replay, because staff control it.
- **Effect:** old links with `/f/demo-lot` no longer open. Print or show the entrance QR again.
- **Risk:** the name was checked with one web search, which found no parking product called BaySense. That is not a trademark check.
- **Affects:** schema.md, api.md, manual.md, phone-setup.md, credits.md, 102.

## D-021 • One website with one entry address
- **Status:** Approved by the user on 2026-12-28 ("ONE complete website with multiple interconnected pages").
- **Choice:**
  1. Everything starts at `/`. The footer of every page lists all pages. The phone menu lists them too.
  2. The entrance display is linked from the homepage, menu and footer. It has a **Main website** button, which disappears in full screen, so drivers at the gate see only the sign.
  3. The operator login is offered only on the laptop that runs the website. Before, phones saw a "Staff login" link that could only be refused.
  4. Staff pages have a **Main website** link.
- **Not changed:** the rule of D-018 that staff pages open only on the laptop, the passphrase, the camera rules of browsers, all addresses and the design.
- **Alternatives:** one long page with every feature (hard to use on a phone, and breaks printed QR codes).
- **Affects:** screens.md, manual.md, 104.

## Questions for the team or guide

|Question|Who answers|Needed by|
|---|---|---|
|Is replacing the Pi acceptable? (D-002)|Faculty guide|Before 019|
|Which ESP32 board do we have? (D-003)|Team|011|
|Where can we film, and who gives permission? (D-004)|Team and site owner|Start now; required at 028|
|Do we allow an early trial? (D-005)|Team|005|
|What is the submission date?|Team|005, for effort estimates|
|Who leads PM, Vision, Platform and Experience?|Team|004|
