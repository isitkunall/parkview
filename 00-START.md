# B7 | Parking project development roadmap

**Start with 001.** Extract the kit into a new working folder. Keep CLAUDE.md and control/ at its root. In Claude, provide access to that workspace or attach the operating agreement, MASTER, STATE, PROGRESS and BRIEF. Optionally include the old slides for source comparison. Paste only the contents of prompts/001-intake.md. Keep the same files as the source of truth in later conversations. Never ask Claude to run all 77 prompts in one turn.

## Planning and execution

1. Complete discovery and design in order. Prompt 019 requests approval of a specific design revision. Record the real response and rerun 019 if needed. Gate 020 checks it. The first implementation task is 021.
2. Use the roadmap to assign a lead. PM owns scope and evidence, Vision owns media and evaluation, Platform owns data and services, Experience owns screens and usability. Have another member review each gate. These are suggested roles. Estimate effort after 005 against the actual calendar. A prompt may take several sessions.
3. For each row, open the matching numbered file. Check direct prerequisites and prior gates. The numbered order is the default. IDs separated by commas mean all required. Shared prerequisites allow independent preparation. Merge and verify in sequence. Physical task 042 may remain OPEN-HW without blocking software. Its absence blocks physical claims.
4. Keep results in control/PROGRESS.csv and evidence/. Use checks/ to close each phase. Never paste a full backlog into a new development conversation. Use control/RECOVERY.md for resume, repair or change review. In chat-only mode save returned artefacts and test locally before accepting PASS.
5. A phase gate checks quality. A release verdict checks what the evidence permits. Gate 077 closes the audit even if the verdict is NO-GO, provided all required reviews are complete. No public launch is authorised.

## Milestones and dependency map

|Phase|IDs|Lead|Exit evidence|
|---|---|---|---|
|P00 Discovery and scope|001–006|PM|A bounded PRD with traceable evidence|
|P01 Architecture and contracts|007–020|PM|A reviewed design baseline and explicit approval|
|P02 Engineering foundation|021–027|Platform|Reproducible local service and test harness|
|P03 Media and computer vision|028–035|Vision|Reproducible, measured bay observations|
|P04 Batch processing and guidance|036–043|Platform|One authoritative, time-aware view of availability|
|P05 Entrance and visitor guidance|044–049|Experience|Usable sign and no-install visitor journey|
|P06 Allocation and stay management|050–058|Platform|Complete anonymous booking flows|
|P07 Validation and environmental study|059–064|Vision|Measured evidence with explicit uncertainty|
|P08 Hardening and refinement|065–071|Experience|A polished release candidate|
|P09 Release and handover|072–077|PM|A reproducible demo and an evidence-based release decision|

## Feature order and acceptance plan

### P00 · Discovery and scope

Walk a driver from mall selection to checkout. Flag every unsupported promise and unowned risk.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|001|Establish the project record|None|Trace each conflict to a source. Include Pi substitution, ESP32 physical test, media rights and instructor question. No invented approvals.|
|002|Investigate Bengaluru facilities|001|Check every claim against its source. Unknown features stay unknown. Without browsing, record pending verification and obtain evidence before claiming a local gap.|
|003|Define users and value|002|Give a counterexample where guidance increases search. Identify a baseline, metric, affected user and disproof criterion for each claim.|
|004|Write the product requirements|003|Map every brief requirement to an ID or a justified exclusion. Ensure CV, ESP testing, QR, advance requests and EVS assessment survive prioritisation.|
|005|Freeze evaluation rules|004|Work through one labelled example and zero denominators. Reject all-unknown as success. Label targets and hypothetical values. State when only distance or time can be reported.|
|006|Gate • Discovery and scope|001, 002, 003, 004, 005|All required rows have reproducible evidence. Recheck earlier gates affected by changes. No unresolved contradictions in this phase.|

### P01 · Architecture and contracts

Trace one vacancy, one conflict and one stale batch across schema, API, screens and tests. Record the approved revision before coding.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|007|Choose the implementation stack|004, 005, 006|Draw data flow and deployment diagrams. Account for one scheduler, laptop limits, Wi-Fi, projector, offline assets and future load limits. Verify dependency compatibility from primary documentation.|
|008|Specify availability and timing|005, 006|Trace A03 at threshold minus one second, equality and plus one second. Include checkout without new evidence, stale vacancy, failed batch, late image, extension and occupied without a timer.|
|009|Specify allocation semantics|008, 006|Simulate two phones taking the last bay, no-show, repeat submission and unexpected occupation. Show one winner, precise messages and no assumption of vehicle identity.|
|010|Design the CV experiment|005, 007, 006|Show how one image and one clip produce per-bay observations. Prevent training/test leakage and future-frame use. Specify treatment of shadows, occlusion, straddling and viewpoint changes.|
|011|Define the ESP interface|010, 006|Trace a valid still, delayed capture and offline device. Separate board evidence from replay. Confirm pin and supply assumptions against exact board documentation or flag as pending.|
|012|Design the facility model|010, 009, 006|Trace a reachable and unreachable bay and two equal paths. Show that a public mall pin supplies no indoor geometry. Include a second test facility for isolation.|
|013|Model trust boundaries|011, 009, 006|Identify misuse, mitigation, test and residual risk per boundary. No public footage, hardcoded secrets or reliance on hidden URLs. Distinguish isolated demo and internet requirements.|
|014|Finalise persistence design|012, 013, 006|Paper-test concurrent holds, retry after timeout, failed batch rollback, restart and deletion. Show how the database prevents two active owners and cross-site joins.|
|015|Freeze service contracts|014, 006|Trace every action to its read or write and persisted effect. Check duplicate request, stale view, invalid token, oversized media, unknown facility and service unavailable responses.|
|016|Specify the design system|015, 006|Check red occupied, orange nearing end, green eligible, held, overdue, uncertain and stale without colour. Provide measurable contrast, touch and readability targets.|
|017|Design all screens and transitions|016, 006|Map every control to a contract and destination. Walk through a QR scan, no-phone visit, advance arrival and reassignment. No unsafe scanning while driving.|
|018|Plan verification and dependencies|017, 011, 005, 006|No orphan requirement or untested critical transition. Include negative cases, controlled clocks, two clients, reset and clean-machine rehearsal.|
|019|Obtain design sign-off|018, 006|Require explicit user approval tied to a revision in control/DECISIONS.md. If pending mark WAITING and stop. Do not grant yourself approval. Track faculty and hardware evidence separately.|
|020|Gate • Architecture and contracts|007, 008, 009, 010, 011, 012, 013, 014, 015, 016, 017, 018, 019, 006|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Explicit design approval is recorded.|

### P02 · Engineering foundation

Start from a clean directory, run tests, restart with persistent data and prove test data cannot affect another environment.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|021|Bootstrap the approved repository|019, 020|Install in a clean environment and validate config. Missing required settings give actionable errors. Check tracked files for secrets.|
|022|Build the verification harness|021, 020|Run a passing test, demonstrate a temporary failing assertion exits nonzero, remove that probe and rerun. No production data touched.|
|023|Implement schema and migrations|022, 014, 020|Apply twice to an empty database, upgrade a previous fixture, reject invalid and duplicate keys and verify rollback after injected failure.|
|024|Implement time and mode boundaries|023, 008, 020|Test boundary equality, backwards time, replay reset and restart. A simulated advance cannot alter physical data or production time.|
|025|Start the local service|024, 015, 020|Healthy service returns the contract. Broken database fails readiness without stack traces. Restart preserves committed state.|
|026|Enforce access boundaries|025, 013, 020|Exercise authorised and unauthorised requests, forged state changes, expired credentials and redacted logs. Public health data contains no personal or secret fields.|
|027|Gate • Engineering foundation|021, 022, 023, 024, 025, 026, 020|All required rows have reproducible evidence. Recheck earlier gates affected by changes. No unresolved contradictions in this phase.|

### P03 · Media and computer vision

Run the same image and clip twice. Compare labels, failures, processing cost and coverage to the frozen pilot criteria.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|028|Prepare permitted media|026, 010, 027|Verify file hashes, timestamps, usable angles, class balance and disjoint sessions. Missing real media blocks real measurements. Synthetic fixtures are only for logic tests.|
|029|Register the camera layout|028, 012, 027|Inspect every polygon over an actual reference image. Reject duplicate IDs, missing nodes, invalid coordinates, resolution mismatch and wrong facility.|
|030|Validate stored images|029, 027|Decode a valid image. Reject corrupt, oversized, duplicate, future and mismatched inputs without publishing a vacancy or leaking file paths.|
|031|Extract recorded observations|030, 027|Use a labelled arrival/departure clip. No future evidence or blending across events. Handle truncated, empty and variable-rate input explicitly.|
|032|Implement the selected classifier|031, 010, 027|Run known empty, occupied and obscured crops. Show reproducible output and runtime. Never present a heuristic score as calibrated probability.|
|033|Reject unreliable evidence|032, 027|Shift a view, darken an image and obscure one bay. Unreliable regions cannot be offered. Verify unaffected regions follow the approved policy.|
|034|Qualify the vision pipeline|033, 005, 027|Report confusion counts, false offers, abstentions, coverage and latency against pilot targets. Preserve untouched evaluation sessions. If targets fail, revise through a decision record and rerun before proceeding.|
|035|Gate • Media and computer vision|028, 029, 030, 031, 032, 033, 034, 027|All required rows have reproducible evidence. Recheck earlier gates affected by changes. No unresolved contradictions in this phase.|

### P04 · Batch processing and guidance

Replay arrival and departure out of order, fail a batch, then recover. Verify all published counts and routes.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|036|Publish complete batches|034, 023, 035|Interrupt a write and replay a duplicate. Readers see no partial batch. An older result cannot replace newer evidence. A failed attempt is visible.|
|037|Schedule bounded analysis|036, 024, 035|Advance controlled time through both intervals, restart and a long job. Exactly one eligible job starts per interval without duplicate publication.|
|038|Build deterministic classroom replay|037, 035|Two resets yield the same ordered counts. Manual steps cannot race the scheduler, touch physical records or relabel old footage as live.|
|039|Compute offerable bays|038, 008, 035|Exhaust the state table with actual records. Count each bay once. No image, stale, failed, held, blocked or unknown evidence never implies free. Time alone can invalidate a result.|
|040|Calculate internal directions|039, 012, 035|Check nearest reachable, tied, blocked, wrong-way, no-path and no-vacancy layouts. An unreachable bay cannot be recommended. Verify route and text agree.|
|041|Connect the device adapter|040, 011, 035|Verify valid, repeated, unauthorised, clock-skewed and interrupted transfers. Device absence shows unavailable. Contract tests never count as physical proof.|
|042|Verify physical ESP capture|041, 035|Observe two scheduled stills through to a saved batch. Disconnect and recover. If equipment is missing keep OPEN-HW, list the steps left and continue only independent software work.|
|043|Gate • Batch processing and guidance|036, 037, 038, 039, 040, 041, 035|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Physical ESP evidence may remain OPEN-HW only for a software-only verdict.|

### P05 · Entrance and visitor guidance

Compare sign and phone at the same revision. At expiry without network both must withdraw misleading guidance.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|044|Build the shared interface|041, 016, 043|Check keyboard focus, text zoom, small screen and offline assets. Force health failure and verify a readable recovery message.|
|045|Expose the operator workflow|044, 038, 043|Operate image then clip through a browser. Reject a public user, double click and bad media. Confirm reset only changes replay and all actions show a real outcome.|
|046|Render entrance availability|045, 039, 043|Run full, stale, no-data and disconnected scenarios. Check 1366×768 and 1920×1080. A frozen tab rechecks on resume. A visitor without a phone can identify a zone.|
|047|Build the mobile guidance page|046, 040, 043|At 320 and 390 px widths follow directions and refresh after occupancy changes. No page overflow or stale green. Unknown site never falls back silently.|
|048|Connect QR and facility links|047, 043|Decode a generated QR, verify the destination against the sign and test a second client. Reject localhost links for phones and untrusted host injection. Reserve physical scan evidence for rehearsal.|
|049|Gate • Entrance and visitor guidance|044, 045, 046, 047, 048, 043|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Physical ESP evidence may remain OPEN-HW only for a software-only verdict.|

### P06 · Allocation and stay management

Use two separate sessions and a one-bay fixture. Finish every flow through UI, API and storage, then inspect counts.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|050|Deliver a short exclusive hold|048, 009, 049|Race two clients for the last bay. Exactly one succeeds. Repeat its request safely. Reject invalid minutes and a stale offer. Verify another session cannot manage it.|
|051|Handle expired and cancelled holds|050, 049|At expiry and after cancellation old evidence cannot restore green where clearance is required. Test double cancel, restart and fresh revalidation.|
|052|Check in and show active stay|051, 049|Try valid, late, duplicate and wrong-owner check-ins. At the colour boundary change badge and text without implying fresh vision. Overstay never frees a bay.|
|053|Extend a stay|052, 049|Extend near expiry and verify orange clears when appropriate. Reject invalid, conflicting or unauthorised requests without mutating the previous deadline.|
|054|Release and revalidate|053, 049|Release twice, ingest a delayed pre-release frame, then a newer occupied and a newer empty frame. Only the eligible last observation permits a new hold.|
|055|Request parking ahead|054, 049|Use the facility link before arrival. Reject past and invalid windows. Pending requests do not hold bays. Verify site isolation, recovery rules and owner-only cancellation.|
|056|Convert an arrival request|055, 049|Test early, valid, late, duplicate and simultaneous direct/advance attempts. No invented availability, double assignment or duplicate consumption.|
|057|Resolve arrival discrepancies|056, 049|Simulate an unexpected car, stale alternative and two competing reallocations. At most one active allocation per visitor. No unsafe release or loop back to the reported bay.|
|058|Gate • Allocation and stay management|050, 051, 052, 053, 054, 055, 056, 057, 049|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Physical ESP evidence may remain OPEN-HW only for a software-only verdict.|

### P07 · Validation and environmental study

Recompute the published metrics from retained records. Distinguish observation error from a change after capture.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|059|Automate cross-role scenarios|057, 058|Run twice from reset. Verify API, rendered badges and persisted state after each action. Include two isolated clients, stale browser and network loss.|
|060|Measure held-out detection|059, 034, 058|Reconcile all labels and confusion counts. Report false offers with denominators and undefined metrics. Never tune against this split. Record failed targets transparently.|
|061|Compare five and ten minutes|060, 058|Show one car arriving between batches. Use independent arrival labels. If unavailable label simulations and withhold empirical turnover claims. Recommend one cadence from evidence.|
|062|Run paired search trials|061, 058|Validate a hand-computable route. Record both arms per trial, trial IDs, outcomes, units and missing values. Keep adverse and zero effects.|
|063|Calculate environmental outcomes|062, 058|Recompute a sample manually, test units, negative benefit and zero baseline. No double counting. Clearly separate observed, simulated and estimated results. Withhold unsupported savings.|
|064|Gate • Validation and environmental study|059, 060, 061, 062, 063, 058|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Physical ESP evidence may remain OPEN-HW only for a software-only verdict.|

### P08 · Hardening and refinement

Retest adverse conditions on the release build. No known critical accessibility, integrity, privacy or reliability failures.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|065|Audit accessibility|063, 064|Complete a keyboard-only booking and text-only route. Verify focus after validation and modal close. Record any unperformed assistive technology test.|
|066|Refine responsive layouts|065, 064|Capture before/after evidence for defects. Test empty, busy, failed and full screens. No clipped controls or horizontal page scroll. Confirm all visible controls work.|
|067|Enforce data lifecycle|066, 064|Age disposable records through retention. Inspect logs, exports, public responses and backups for private fields. Verify deletion and valid surviving references.|
|068|Review defensive controls|067, 064|Replay role matrix and input boundary tests. Public users cannot mutate operator data or access footage. Record unresolved advisories and deployment restrictions.|
|069|Measure and optimise|068, 064|Compare repeated before/after results to frozen budgets including p95, sample count and peak memory. Recheck deterministic output and single-winner holds.|
|070|Prove recoverability|069, 064|Interrupt a batch and restore into a new directory. Verify record counts, active holds, stale suppression and integrity. Record recovery time and any data loss.|
|071|Gate • Hardening and refinement|065, 066, 067, 068, 069, 070, 064|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Physical ESP evidence may remain OPEN-HW only for a software-only verdict.|

### P09 · Release and handover

Rehearse on the target setup. Publish separate verdicts for software replay, board integration, EVS evidence and public operation.

|ID|Work item|Requires|Acceptance evidence|
|---|---|---|---|
|072|Package the local deployment|070, 071|Install in a fresh location. Start one scheduler, verify the configured phone URL, stop and roll back. Record actual OS tests and any unverified environment.|
|073|Write operating documentation|072, 071|Follow the documentation from an empty workspace. Verify links, commands, screenshots and naming against the current build. Remove obsolete instructions.|
|074|Rehearse the viva|073, 071|Record actual elapsed time, scan device, setup, failures and repeatability. Repeat from reset. Flag missing hardware or real device checks explicitly. Do not pass simulated scans as physical ones.|
|075|Run release regression|074, 071|Every must-have has a current result and evidence path. Mark unavailable checks unverified. A fix changes the candidate and invalidates affected results.|
|076|Issue final readiness decision|075, 071|Verify each claim from evidence. Block any affected release on missing mandatory proof, critical failure or unapproved change. A truthful NO-GO is valid audit output. Do not deploy publicly.|
|077|Gate • Release and handover|072, 073, 074, 075, 076, 071|All required rows have reproducible evidence. Recheck earlier gates affected by changes. Physical ESP evidence may remain OPEN-HW only for a software-only verdict.|
