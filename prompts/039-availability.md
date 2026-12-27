C — Context
B7 parking project · P04 Batch processing and guidance · task 039. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 038, 008, 035. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Compute offerable bays. Implement one shared decision function and facility read endpoint using the approved truth table and actual storage. Include as-of time, confidence status, reason, count, validity deadline and version.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Use deterministic time examples and show persisted effects.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Platform lead, the four-student BMSIT&M team and the reviewer responsible for one authoritative, time-aware view of availability.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Exhaust the state table with actual records. Count each bay once. No image, stale, failed, held, blocked or unknown evidence never implies free. Time alone can invalidate a result.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/039.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 039.
