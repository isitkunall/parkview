# Candidate readiness record
Candidate / build hash • `fd3f99946bf2`, version 2.0 (code; get it with `python scripts\package.py --id`)    Reviewer / date • prepared by Claude, 2026-12-27; **team reviewer pending**    Environment • Windows 11 build 26300, i5-1155G7, Python 3.12.10, Edge

Results are PASS, FAIL, UNVERIFIED or justified N/A. Owners are roles, because names are not assigned. The deadline is not known, so retests are due **before the viva**.

|Area|Required evidence|Result|Evidence link and revision|Risk, owner, retest date|
|---|---|---|---|---|
|Scope|Approved PRD, decisions, trace matrix|PASS|evidence/019, 094; docs/trace.csv|Team should read D-012 to D-018. PM|
|Scope|Faculty dependencies|UNVERIFIED|docs/decisions.md D-002|No reply about the Raspberry Pi. Old slides 8–10 still name it. PM, before the viva|
|Reproduction|Clean install, migrations, offline launch, rollback|PASS|evidence/072, 095|One laptop only. Try a second one. Platform|
|Vision|Media provenance, session split|PASS|evidence/028, 060|Public photos from Brazil, not our site. Vision|
|Vision|Precision and coverage, three unseen days together|PASS|evidence/060|96.8% precision, 1.6% wrongly offered, 93.7% coverage. Likely ranges for the first two cross the targets. Vision|
|Vision|The sunny day alone, 15 April|FAIL|evidence/060|78.5% precision, 3.5% wrongly offered. Dark cars in low sun. Needs a new method **and new unseen days**. Vision|
|Vision|Failed views|PASS|evidence/033|Synthetic movement, darkness and blur. Vision|
|Time|Both cadences, stale and offline expiry, out-of-order recovery|PASS|evidence/036, 037, 044, 061|—|
|Guidance|Accessible directions, route conflicts|PASS|evidence/057, 065|No screen reader was used. Experience|
|Guidance|Exact-bay guidance fails at most 10%|FAIL|evidence/061|23.7% at 5 minutes. Zone guidance replaced it (D-013), and still fails 18.3%. Experience|
|Guidance|Projector and phone scan|UNVERIFIED|evidence/074, 079, 089|Never tried with real devices. Experience, before the viva|
|Guidance|Pass check with a real webcam|UNVERIFIED|evidence/087|Passed with a simulated camera. A typed code always works. Platform, before the viva|
|Allocation|Concurrency, ownership, retries, arrival, expiry, extension, cancellation|PASS|evidence/058, 082, 094|A car without the app can still take a held bay. Platform|
|ESP|Board identity, two real captures, disconnect and recovery|UNVERIFIED|evidence/042|OPEN-HW. No board. PM|
|EVS|Raw paired trials, negative results, units, source factors|PASS|evidence/062, 063|Median saving 0. Schematic distances. No CO₂ claim. Vision|
|Privacy and access|Role matrix, safe logs, retention, exports|PASS|evidence/067, 068, 079, 084|Plain http, one shared passphrase. Platform|
|Privacy and access|Consent for own footage|N/A|D-004|No own footage exists. Needed before filming. PM|
|Reliability|p95, memory, restart, backup restore, operator guide|PASS|evidence/070, 073, 094, 095|Changes after the last backup are lost. Platform|
|Public operation|Site consent, hosting, secure transport, access review, abuse controls, monitoring, support and incident plan|UNVERIFIED|—|None of these exist. Outside the academic build. PM|

## Verdicts

|Release|Verdict|Why|What changes it|
|---|---|---|---|
|Local replay for the viva|**NO-GO**|The software passes. Phone scan, projector, rehearsal and team review are missing|Finish evidence/074 with real devices, then review gate 077|
|Physical ESP32|**NO-GO**|No board and no real capture|All steps in docs/bench.md|
|EVS claims (less distance, fuel or CO₂)|**NO-GO**|Median saving is zero, and no real distance was measured|Measured trials at a real site. The zero result itself may be reported|
|Public deployment|**NO-GO**|No site consent, encryption, monitoring or support|A separate project and approval|

No critical failure is open: no double allocation, private data exposure or data loss was found. The team may use the software now to practise.

## Handover inventory

|Item|Where|
|---|---|
|Installable package and its SHA-256|`release\`|
|File list with fingerprints|`VERSION.json` in the package|
|Decisions|docs/decisions.md, control/DECISIONS.md|
|Exact package versions|requirements.txt, requirements-dev.txt|
|Runbook and demo|docs/manual.md, docs/demo.md|
|Test report|evidence/094.md, evidence/data/094-speed.json|
|Demo photo list and sources|`media\manifest.csv` in the package|

Reopen this record after any code change: the candidate ID will be different.
