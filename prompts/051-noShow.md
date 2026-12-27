C — Context
B7 parking project · P06 Allocation and stay management · task 051. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 050, 049. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Handle expired and cancelled holds. Implement cancel, deadline processing, no-show cleanup, local expiry display and clearance rules. Use server time even across restart.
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
At expiry and after cancellation old evidence cannot restore green where clearance is required. Test double cancel, restart and fresh revalidation.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/051.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 051.
