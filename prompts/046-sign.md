C — Context
B7 parking project · P05 Entrance and visitor guidance · task 046. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 045, 039, 043. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Render entrance availability. Build the projector view with facility, eligible counts, zones, route cues, last observation, data age, mode and fallback. Implement bounded reload and local expiration without live push.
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
Run full, stale, no-data and disconnected scenarios. Check 1366×768 and 1920×1080. A frozen tab rechecks on resume. A visitor without a phone can identify a zone.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/046.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 046.
