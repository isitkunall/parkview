C — Context
B7 parking project · P06 Allocation and stay management · task 056. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 055, 049. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Convert an arrival request. Add arrival redemption with window checks and atomic conversion through the same hold service. Return route or a truthful no-space response with retry instructions.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Trace each action through UI, service, transaction and refreshed view.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Platform lead, the four-student BMSIT&M team and the reviewer responsible for complete anonymous booking flows.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Test early, valid, late, duplicate and simultaneous direct/advance attempts. No invented availability, double assignment or duplicate consumption.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/056.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 056.
