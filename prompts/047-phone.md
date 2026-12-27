C — Context
B7 parking project · P05 Entrance and visitor guidance · task 047. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 046, 040, 043. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Build the mobile guidance page. Render a facility-specific responsive page with source age, availability, map, route text and refresh. Make advice clearly non-exclusive. Handle expired or missing routes.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Use the shared visual language and describe observable browser states.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Experience lead, the four-student BMSIT&M team and the reviewer responsible for usable sign and no-install visitor journey.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
At 320 and 390 px widths follow directions and refresh after occupancy changes. No page overflow or stale green. Unknown site never falls back silently.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/047.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 047.
