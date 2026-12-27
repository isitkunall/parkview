C — Context
B7 parking project · P02 Engineering foundation · task 022. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 021, 020. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Build the verification harness. Configure the approved test runner, linting, isolated temporary storage, deterministic time fixtures, test command and local quality script.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Use small, reviewable changes with repeatable commands and explicit failure paths.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Platform lead, the four-student BMSIT&M team and the reviewer responsible for reproducible local service and test harness.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Run a passing test, demonstrate a temporary failing assertion exits nonzero, remove that probe and rerun. No production data touched.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/022.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 022.
