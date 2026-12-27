# Product requirements

**Computer Vision Empty Parking Lot Slot Detection and Emissions Minimizer**

Group B7 • BMSIT&M • Environmental Science • faculty guide Dr. Ravi Hosur

**Status: approved as R1 on 2026-12-26 (D-001).** Requirements written in task 004; consolidated in task 019 as **design revision R1**. Linked documents hold the detail and form part of R1.

## 1. Decision summary and scope

**Problem.** Drivers search for empty bays without knowing which way to turn. **Technical contribution:** find empty bays from one fixed camera view, using an image every 5 minutes. **Environmental question:** does guidance from slightly old images reduce the distance driven while searching? **Main limit:** one small layout, and no control over who parks where.

### Scope
- One schematic level, one entrance, two aisles, one camera view, **10 bays: A01–A05 and B01–B05**.
- One small second facility, used only to test that sites stay separate.
- A laptop runs everything. A monitor or projector is the entrance sign. Phones open a web page on the same Wi-Fi.
- An ESP32-CAM sends periodic still images and is tested separately. The demo works without it.

### Priorities
**M** = must have, **S** = should have, **C** = could have.

### Changes from the Review 1 slides
|Slides|Now|Why|
|---|---|---|
|Raspberry Pi|Laptop plus ESP32-CAM|Team constraint. **Faculty reply still needed (D-002)**|
|Live video|One batch every 5 minutes|Team constraint; lets us study information age|
|Thresholding or Hough|OpenCV baseline, with a detector as fallback|Chosen on pilot evidence|
|CO₂ saved as a success measure|Distance and time first; CO₂ only as an estimate|No physical fuel measurement|

### Excluded
Raspberry Pi, per-bay sensors, video streaming, live detection, push updates, native app, compulsory account, payments, number-plate recognition, indoor GPS, gate control, public footage, real mall integration, public hosting.

## 2. Research

See [local.md](local.md) and [problem.md](problem.md). Bay detection and online parking booking already exist in Bengaluru, so we do not claim to be first. Our testable idea is age-aware guidance. No local gap is proven.

## 3. Journeys and decision rules

### User stories
1. As a walk-in driver, I scan the QR while safely stopped, get a bay held for a few minutes and follow a short route.
2. As a driver **without a phone**, I read the sign and follow the arrow to a zone.
3. As a visitor planning ahead, I send a request and clearly see that it is not a guarantee.
4. As a driver whose bay is taken, I report it and get another bay or an honest "none available".
5. As a driver who **loses connection**, I still have my bay and written route on screen, and old availability hides itself.
6. As an operator, I run the next batch, see failures and reset only the replay.
7. As an examiner, I can trace each result to its evidence.

### Main rules
- **Offer a bay only when** the image is fresh, shows it vacant, was taken after any event that needs a recheck, and the bay is reachable, open and not allocated.
- **Fresh** means less than 7 minutes since capture at the 5-minute interval, or 12 at the 10-minute interval. At exactly the limit it is out of date.
- **Red** in use or occupied. **Orange** within 10 minutes of the visitor's own planned end. **Green** needs fresh evidence. Time passing or checkout never makes a bay green.
- **Hold** 5 minutes. **Stay** 15 to 240 minutes, up to 360 with extensions. **Request** pending, never a guarantee.

The full state table, the A03 timeline and the two-phone case are in [states.md](states.md) and [allocation.md](allocation.md).

## 4. Requirements

All numbers are **proposed targets** until measured. Definitions are in [metrics.md](metrics.md) and [states.md](states.md).

### Functional
|ID|Pri|Requirement|Accepted when|
|---|---|---|---|
|FR-01|M|Classify each bay as vacant, occupied or uncertain from a still image|Unseen-session targets in metrics.md are reported and met|
|FR-02|M|Do the same from a recorded clip, using only frames up to the batch time|A labelled arrival clip gives the right state with no later frame used|
|FR-03|M|Reject shifted, dark, blurred or blocked evidence|Rejected bays are never offered|
|FR-04|M|Run one batch every 5 minutes, or 10 if configured|One batch per interval across a restart and a long job|
|FR-05|M|Publish a batch completely or not at all; never replace newer with older|Interrupted, duplicate and late batches leave correct results|
|FR-06|M|Use one rule for offerable bays on sign, phone and hold|All three agree at the same version|
|FR-07|M|Separate "full", "none confirmed" and "availability unknown"|Each case shows its own wording|
|FR-08|M|Entrance sign with count, zone arrows, image time, age and QR|Readable at the tested distance; hides expired advice|
|FR-09|M|QR opens the correct facility page|A phone reaches the same facility as the sign|
|FR-10|M|Phone page with map, status, text directions and refresh|Works at 320 px without sideways scrolling|
|FR-11|M|Useful guidance without a phone|A tester picks the correct zone from the sign alone|
|FR-12|M|Route to the nearest reachable offerable bay, respecting one-way aisles|Tied, blocked and no-route cases behave as specified|
|FR-13|M|Hold one bay for one visitor for 5 minutes|Two phones, last bay: exactly one succeeds|
|FR-14|M|Cancel or expire a hold safely|Bay is not offered until a newer image shows it empty|
|FR-15|M|Check in, show active stay, ending soon and overdue|States change at exact boundaries; overdue never frees a bay|
|FR-16|M|Extend a stay|Invalid or conflicting requests leave the old time unchanged|
|FR-17|M|Release early or on time|Only a later vacant image makes the bay available|
|FR-18|M|Report a taken bay and get another|One active allocation per visitor; reported bay not offered again until rechecked|
|FR-19|M|Facility link and selector before arrival|Correct site opens; unknown site shows an error, not a default|
|FR-20|M|Advance request for a facility, window and stay|Receipt says pending and not guaranteed|
|FR-21|M|Turn a request into a hold on arrival|Works once, in the window, only if a bay is offerable|
|FR-22|M|Restricted operator page for media, batches and blocked bays|Public users are refused|
|FR-23|M|Classroom replay with "next snapshot", simulated clock and reset|Two resets give the same counts; labelled as replay|
|FR-24|M|Accept authenticated stills from an ESP32-CAM|Valid accepted; repeated, forged and future images refused|
|FR-25|M|Physical ESP32 bench test|Two real captures and one recovery recorded. **Stays OPEN-HW without a board**|
|FR-26|M|Keep facilities separate|No data or hold crosses sites|
|FR-27|M|Measure detection on unseen sessions|Counts and denominators published|
|FR-28|M|Compare 5 and 10 minute intervals|Same events used for both|
|FR-29|M|Paired guided and unguided trials|Failures and negative results kept|
|FR-30|M|Estimate environmental effect|Units, sources and labels shown; withheld if unsupported|
|FR-31|C|Dark display theme for the sign|Same contrast targets met|

### Non-functional
|ID|Pri|Requirement|Target|
|---|---|---|---|
|NFR-01|M|Hold response on the demo laptop|95% within 500 ms, 20 clients|
|NFR-02|M|Availability page response|95% within 1 s, 20 clients|
|NFR-03|M|Batch processing|95% within 20 s for a still, 60 s for a clip|
|NFR-04|M|Memory for web and worker together|At most 1 GB|
|NFR-05|M|Accessibility|WCAG 2.2 AA contrast, keyboard use, 44 px targets, no colour-only meaning|
|NFR-06|M|Works on local Wi-Fi without internet|All assets served locally|
|NFR-07|M|Expired guidance hides itself offline|Within 2 s of the limit, on sign and phone|
|NFR-08|M|No double holds, including retries and restarts|Zero in race tests|
|NFR-09|M|Recover from failure|Restart keeps committed data; restore tested|
|NFR-10|M|Privacy and retention|No faces, plates or footage in public; retention limits enforced|
|NFR-11|M|Operator and device access control|Role matrix passes|
|NFR-12|M|Validate all input on the server|Boundary tests pass|
|NFR-13|M|No streaming, live detection or push|No detection between batches|
|NFR-14|M|Local demo only|Not exposed to the internet|
|NFR-15|M|Repeatable Windows setup|Installs in a clean folder from written steps|

**Old count at submission:** the server ignores the count shown in the browser and rechecks. If the bay changed, the visitor gets another offerable bay with a notice, or an honest refusal.

### Coverage of the brief
|Brief topic|Requirements|
|---|---|
|Entrance screen, QR, no-phone use|FR-08, 09, 11|
|Phone journey, extension, release, cancellation, taken bay|FR-10, 13–18|
|Planning ahead|FR-19–21|
|One small site and a second sample site|FR-12, 26|
|Batches, schedule and classroom replay|FR-02, 04, 05, 23; NFR-13|
|Availability and time rules|FR-06, 07, 14–17|
|Computer vision|FR-01–03, 27|
|ESP32 role|FR-24, 25|
|Value and environment|FR-28–30|
|Privacy, access, reliability|FR-22; NFR-08–12|

**Justified exclusion:** capacity commitments for advance requests. Without gates or continuous viewing we cannot honour them.

Each requirement is linked to its design, build task, test and owner in [trace.csv](trace.csv).

## 5. Computer vision, hardware and software

|Topic|Decision in R1|Detail|
|---|---|---|
|Detection|Fixed bay areas with OpenCV; uncertain results allowed|[vision.md](vision.md)|
|Fallback|YOLOX-S if vacant precision is under 95% or coverage under 85% on calibration data|[vision.md](vision.md)|
|Batches|Every 5 minutes; 10 for comparison; publish all or nothing|[states.md](states.md)|
|Camera hardware|ESP32-CAM still every 5 minutes, signed upload|[device.md](device.md)|
|Software|Python 3.12, Flask, waitress, OpenCV, SQLite; separate web and worker processes|[architecture.md](architecture.md)|
|Data|One database per mode; the database refuses double holds|[schema.md](schema.md)|
|Services|Calls, limits and errors|[api.md](api.md)|
|Layout|Two one-way aisles, 10 bays, schematic only|[layout.md](layout.md)|
|Privacy and access|Four roles, short retention, local network only|[privacy.md](privacy.md)|

The architecture and sequence diagrams are in [architecture.md](architecture.md). Parts are listed in [device.md](device.md); **INR prices still need quotes**.

## 6. Interface

Layouts, wording and all states are in [screens.md](screens.md). Colours, sizes and accessibility are in [design.md](design.md). The sign shows count, zones, image time, age and QR. Observed facts and visitor estimates are labelled differently.

## 7. Verification and environmental evaluation

- **Detection:** four targets on unseen sessions, all required together.
- **Arrival:** detection errors are separated from changes after the image.
- **Search trials:** 200 paired simulated trials per interval, with failures kept.
- **Environment:** distance first. CO₂ is an estimate. The hypothetical example gives about 10 to 17 g per trip, which is small.
- **Decision rule:** more than 10% failed guidance changes bay guidance to zone guidance.

Rules are in [metrics.md](metrics.md), tests in [tests.md](tests.md).

## 8. Delivery plan and viva

The rough 12-week order is in [tests.md](tests.md). Real dates need the submission deadline.

### Workstreams
Names are suggestions until the team assigns people.

|Lead|Owns|Requirements|
|---|---|---|
|PM|Scope, evidence, faculty contact, final report|FR-25 follow-up, NFR-14, 15|
|Vision|Media, labels, detection, evaluation|FR-01–03, 27–30|
|Platform|Database, service, batches, holds, device intake|FR-04–07, 12–18, 20–24, 26; NFR-01–04, 08–13|
|Experience|Sign, phone, operator pages, accessibility|FR-08–11, 19, 31; NFR-05–07|

### Main risks
|Risk|Effect|Action|Owner|
|---|---|---|---|
|No permitted footage|No real accuracy result|Ask now; public dataset for method checks|Vision|
|Guide requires a Raspberry Pi|Design changes|Send the D-002 question now|PM|
|No ESP32 board|Hardware claim stays open|Confirm or buy by the design stage|PM|
|Back row hidden by front row|Uncertain bays|High camera; pilot early|Vision|
|Too much booking work|Detection is rushed|Detection gate 035 comes first|PM|
|Saving too small to matter|Weak environmental result|Report honestly; study information age|Vision|
|Venue Wi-Fi blocks phones|QR fails in the viva|Own hotspot; typed address; screenshots|Platform|

### Five-minute demo (replay, prepared images and one clip)

|Time|Action|Expected|
|---|---|---|
|0:00|State the question and show "Replay – simulated time"|Mode visible|
|0:30|Next snapshot|Count, zones and image time appear|
|1:00|Scan the QR; hold a bay for 60 min|Bay, route and expiry|
|1:30|Second phone tries for the last bay|One winner, clear message|
|2:00|Check in; next snapshot from the clip|In use, then seen by the camera|
|2:30|Advance to the orange time; extend|Orange, then red|
|3:00|Load the shifted image|"Latest update failed"; then unknown at the limit|
|3:30|Load a good image|Recovery with a new time|
|4:00|Release; show it is not green; next vacant image|Green only after the image|
|4:30|Show measured detection and search results, with limits|Numbers with denominators|

**Reset:** operator page, type RESET. **No network:** run the sign and phone page in two windows on the laptop, and say that no phone scan was shown. **No ESP32:** show the dated bench record, or say the hardware test is open.

### Likely viva questions

|Question|Short answer|
|---|---|
|Why not live video?|We study how old information can be before it misleads, with little computing|
|Is this new?|Bay detection and booking already exist here. We test showing and limiting information age|
|Why no Raspberry Pi?|Answer depends on the faculty reply (D-002)|
|Can you guarantee a space?|No. There is no gate, and the camera cannot tell whose car it is|
|Why is a released bay not green?|The car may still be there. We wait for a newer image|
|What if detection is wrong?|We count it separately from later changes, and unclear bays are not offered|
|How much CO₂ is saved?|Only an estimate, a few grams per trip in our example. Some trips get longer|
|Why OpenCV before a neural network?|Simple and explainable; a measured trigger decides on switching|
|Does the score mean 95% sure?|No. It is a diagnostic value, not a probability|

## Decision sheet

|Item|R1|
|---|---|
|Algorithm|Bay areas with edges and adaptive threshold; YOLOX-S fallback|
|Hardware|Laptop, monitor or projector, phones, ESP32-CAM|
|Stack|Python, Flask, waitress, OpenCV, SQLite|
|Data|Batches, bay results, allocations, requests; one database per mode|
|Timing|5 min interval, 7 min limit, 5 min hold, 10 min orange|
|Reservation|Pending request, then a short in-app hold; no guarantee|
|Environment|Paired distance; estimated CO₂|
|Excluded|See section 1|
|Biggest risks|No footage, Pi decision, camera angle, workload|
|Build order|Foundation, detection, batches, sign and phone, holds, trials, hardening, release|

**Still open for the team or guide:** Pi replacement (D-002), ESP32 board (D-003), media permission (D-004), early trial (D-005), study setting (D-006), deadline and role names.
