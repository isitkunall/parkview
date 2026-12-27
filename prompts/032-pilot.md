C — Context
B7 parking project · P03 Media and computer vision · task 032. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 031, 010, 027. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Implement the selected classifier. Implement preprocessing and per-polygon inference from the approved baseline. Emit class, diagnostic score, ROI version and reason. Add a local pilot report.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Keep calibration, evidence and interpretation separate. Show units and input provenance.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Vision lead, the four-student BMSIT&M team and the reviewer responsible for reproducible, measured bay observations.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Run known empty, occupied and obscured crops. Show reproducible output and runtime. Never present a heuristic score as calibrated probability.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/032.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 032.
