C — Context
B7 parking project · P06 Allocation and stay management · task 052. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 051, 049. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Check in and show active stay. Implement owner-only check-in, active stay view, expected departure and orange threshold. Keep physical and declared states separate. Show unconfirmed arrival when appropriate.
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
Try valid, late, duplicate and wrong-owner check-ins. At the colour boundary change badge and text without implying fresh vision. Overstay never frees a bay.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/052.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 052.
