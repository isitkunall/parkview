C — Context
B7 parking project · P06 Allocation and stay management · task 054. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 053, 049. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Release and revalidate. Implement early departure and normal checkout through UI and storage. Record evidence cutoff and prevent older observations from reviving availability.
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
Release twice, ingest a delayed pre-release frame, then a newer occupied and a newer empty frame. Only the eligible last observation permits a new hold.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/054.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 054.
