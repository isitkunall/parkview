# Project record and document index

Group B7 • BMSIT&M • created by task 001 on 2026-12-26 • snapshot `S-001`

This page records what we were given, what it asks for and where the sources disagree. Decisions are in [decisions.md](decisions.md). Approvals are recorded only in [control/DECISIONS.md](../control/DECISIONS.md).

IDs here (`SRC`, `SL`, `RC`, `C`) are for tracing sources. Stable requirement IDs are created in task 004.

## 1. Registered title

**Computer Vision Empty Parking Lot Slot Detection and Emissions Minimizer**

Same wording in BRIEF line 9, MASTER heading and deck slide 1. Do not change it.

## 2. Source inventory

|ID|Source|SHA-256 (first 12)|Role|Limits|
|---|---|---|---|---|
|SRC-1|`CLAUDE.md`|2D252262C13B|How we work|Governs execution|
|SRC-2|`control/MASTER.md`|4E686A597F9F|Fixed rules 1–6 and authority order|Governs scope, below newer explicit team instructions|
|SRC-3|`control/BRIEF.md`|DF43C273E233|Product detail|Its "return one PRD" instruction is replaced by the staged tasks (C-08)|
|SRC-4|`00-START.md`|A9E83B34B3A0|Roadmap and acceptance checks|Lead roles are suggestions|
|SRC-5|`prompts/`, `checks/`|77 and 10 files|Work orders and gate lists|Not proof that work happened|
|SRC-6|`Navigator.html`|D4B1C0E50C46|Offline prompt viewer|Does not store progress|
|SRC-7|`Combined_ESP_Review1_Presentation.pptx`, 12 slides, kept outside this workspace|0A6E5CFAA877|Historical Review 1 deck|Text read; pictures not reviewed. Claims and references not verified. Slide 1 has student USNs, so do not republish it|

**Not supplied:** parking photos or clips, filming permission, ESP32 board or model number, any reply from the faculty guide, project deadline, team role assignments, application code.

**Authority order** (MASTER, "Authority and context budget"): latest explicit team instruction, then approved decisions and PRD, then MASTER fixed rules (conflicts must be raised, not silently changed), with BRIEF for detail. The deck never overrides these.

## 3. What the old slides require

|ID|Slide requirement|Slide|Standing now|
|---|---|---|---|
|SL-1|Detect free and occupied slots from a fixed camera|8, 9|Kept|
|SL-2|Process on a Raspberry Pi|8, 9, 10|Excluded by the team; faculty view open (C-01)|
|SL-3|Use pixel-intensity thresholding or Hough transforms|8, 9, 10|Candidate only (C-03)|
|SL-4|Show the count on an electronic entry display|8, 9|Kept as a laptop monitor or projector (C-04)|
|SL-5|Live video and live availability data|9, 10|Replaced by batches (C-02)|
|SL-6|Estimate idling time, fuel and CO₂ avoided|9, 10|Kept with stricter evidence rules (C-05)|
|SL-7|Measure accuracy against manual counts, in varied lighting|10|Kept and extended to per-bay labels|
|SL-8|Test outdoors on "our own bay"|7, 10|Open (C-06)|

Slide 8 presents SL-1 to SL-4 as the **given problem statement (Topic 38)**, so they are more than the team's own earlier choices.

## 4. Revised constraints now in force

|ID|Constraint|Source|
|---|---|---|
|RC-1|No Raspberry Pi|BRIEF line 13; MASTER intro|
|RC-2|Batches every 5 or 10 minutes; no streaming, live inference or push updates|BRIEF line 23; MASTER rule 1|
|RC-3|A meaningful ESP32-family role, tested separately; replay works without hardware|BRIEF line 15; MASTER intro|
|RC-4|One level, one entrance, one fixed view, about 8–12 bays (adjustable)|BRIEF line 22; MASTER rule 2|
|RC-5|Entrance display plus QR web page; useful without a phone; no app install or compulsory account|BRIEF lines 19–20; MASTER rule 2|
|RC-6|Offer a bay only on fresh, confident evidence of vacancy with no block or conflicting allocation. Time passing or checkout never makes a bay green|BRIEF lines 29–30; MASTER rule 3|
|RC-7|Advance requests are pending and rechecked on arrival; holds are short and exclusive|BRIEF line 31; MASTER rule 4|
|RC-8|Paired guided and unguided comparison including failures; no citywide savings claims|BRIEF lines 87–88; MASTER rule 5|
|RC-9|No number-plate recognition, payments, per-bay sensors, native app or public footage|BRIEF line 15; MASTER rule 2|
|RC-10|No code or scaffolding before design approval (019) and gate 020|SRC-1; SRC-4|

Python, OpenCV and SQLite are **candidates**, not decisions (MASTER rule 6). They are settled in task 007.

## 5. Conflicts and how each is handled

|ID|Conflict|Side A|Side B|Handling|Owner task|
|---|---|---|---|---|---|
|C-01|Processing hardware|Topic 38 names a Raspberry Pi (slide 8)|"Raspberry Pi is explicitly excluded" (BRIEF line 13)|Plan on a laptop. Faculty view open, D-002|002–019|
|C-02|Live or batch|"streams live video" (slide 10); "live slot-availability data" (slide 9)|Batches every 5–10 minutes (BRIEF line 23)|Batch governs. Mention it in the faculty question|008|
|C-03|Detection method|Thresholding or Hough, no training dataset (slides 8, 10)|Compare OpenCV baseline with a lightweight pretrained detector (BRIEF line 73)|Open until the design; choose on pilot evidence|010, 034|
|C-04|Entry display|"electronic entry display" (slide 8)|Laptop monitor or projector represents it (BRIEF line 78)|Projector for the demo. Mention it in the faculty question|011, 016|
|C-05|Emissions result|Success is fuel and CO₂ saved (slide 9)|If factors or distances cannot be justified, report time or distance only (BRIEF line 88)|Brief governs. No savings figure promised|005, 063|
|C-06|Setting|Outdoor lot (slide 7)|Mall parking as study context (BRIEF line 57)|Open, D-006. Lighting and angle depend on it|002, 010|
|C-07|Physical ESP32 evidence|Meaningful hardware role required (BRIEF line 15)|No board confirmed (MASTER: "Do not assume a board")|Software may proceed; physical claims stay OPEN-HW, D-003|011, 042|
|C-08|One-shot or staged PRD|"Return one PRD" (BRIEF line 49)|"Work on exactly one numbered prompt per turn" (CLAUDE.md)|Staged work governs; PRD written at 004, consolidated at 019|004, 019|
|C-09|Early feasibility test|"a first feasibility experiment" (BRIEF line 93)|"Even scaffolding and pilot code wait for approval" (CLAUDE.md)|No early code. The team may approve an exception, D-005|005, 010|
|C-10|Two decision files|`control/DECISIONS.md`|`docs/decisions.md` (prompt 001)|control/ holds status and approval; docs/ holds reasoning. Same D-IDs|All|

## 6. Slide claims to check before reuse

None of the deck's statistics, references or results has been verified. Points found by reading alone:

- **Slide 4:** the 8–74% cruising range, the 3.5–14 minute search time and the idling rates need checking at source, including whether they suit a private parking facility in India.
- **Slide 11:** "≈30–73 g CO₂" per idling minute. Using the slide's own inputs, 0.2–0.5 gal/h × 8,887 g/gal ÷ 60 gives 29.6–74.1 g, so the top value should be about 74 g. The inputs remain unverified, and moving while searching is not idling.
- **Slide 7:** says none of the papers measures idling or CO₂ saved. That covers only the four papers compared. Reference [7] is titled as a study of CO₂ from cruising in an open parking lot and must be read before any gap is claimed.
- **Slide 12:** references [2], [3], [7] and [9]–[12] are not discussed by name on the survey slides.

## 7. Document map

|File|Purpose|Status|
|---|---|---|
|docs/INDEX.md|This record|Created, 001|
|docs/decisions.md|Decision reasoning and open questions|Created, 001|
|[docs/local.md](local.md)|Bengaluru sites|Created, 002; field visits pending|
|[docs/problem.md](problem.md)|Users and value|Created, 003|
|[docs/PRD.md](PRD.md)|Requirements|Design revision R1, approved|
|[docs/metrics.md](metrics.md)|Evaluation rules|Created, 005|
|[docs/architecture.md](architecture.md)|Software and network|Created, 007; part of R1|
|[docs/states.md](states.md)|Availability and timing|Created, 008; part of R1|
|[docs/allocation.md](allocation.md)|Holds, stays, requests|Created, 009; part of R1|
|[docs/vision.md](vision.md)|Detection experiment|Created, 010; part of R1|
|[docs/device.md](device.md)|ESP32-CAM|Created, 011; part of R1|
|[docs/layout.md](layout.md)|Facility schematic|Created, 012; part of R1|
|[docs/privacy.md](privacy.md)|Privacy and threats|Created, 013; part of R1|
|[docs/schema.md](schema.md)|Database|Created, 014; part of R1|
|[docs/api.md](api.md)|Service contracts|Created, 015; part of R1|
|[docs/design.md](design.md)|Design system|Created, 016; part of R1|
|[docs/screens.md](screens.md)|Screens|Created, 017; part of R1|
|[docs/tests.md](tests.md)|Test and delivery plan|Created, 018; part of R1|
|[docs/trace.csv](trace.csv)|Requirement links|Created, 018; part of R1|
|[docs/approval.md](approval.md)|Approval request for R1|R1 approved, 019|
|[docs/pilot.md](pilot.md)|Detection pilot, PKLot|Created, 034|
|[docs/bench.md](bench.md)|Camera board test|Created, 042; OPEN-HW|
|[docs/phone-setup.md](phone-setup.md)|Phones, QR and Wi-Fi|Created, 048|
|[docs/evaluation.md](evaluation.md)|Detection and delay results|Created, 060–061|
|[docs/environment.md](environment.md)|Search trips and environment|Created, 062–063|
|[docs/recording.md](recording.md)|How to record and check footage|Created, 028|
|[docs/manual.md](manual.md)|Operator, visitor, problems, backup, data, limits|Created, 073|
|[docs/demo.md](demo.md)|Demo script and viva questions|Created, 074|
|[docs/redesign/plan.md](redesign/plan.md)|Website redesign, tasks 078–096|Approved|
|[docs/redesign/log.md](redesign/log.md)|Small decisions made while building|078 onwards|
|[docs/redesign/result.md](redesign/result.md)|Before and after, features, ten quality questions|Created, 095|
|[docs/redesign/v3.md](redesign/v3.md)|Version 3 (BaySense): what changed, before and after, what needs real devices|Created, 101|
|[docs/credits.md](credits.md)|Fonts, photos, code and licences|Created, 080|
|[README.md](../README.md)|Set up, start and test|Created, 021|
|evidence/|One record per task|001 onwards|
