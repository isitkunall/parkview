C — Context
B7 parking project · P04 Batch processing and guidance · task 042. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 041, 035. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Verify physical ESP capture. Implement the approved board-side capture setup or firmware and run a physical bench trial. Document wiring, build, configuration, interval and evidence in docs/bench.md. Keep credentials external.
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
Observe two scheduled stills through to a saved batch. Disconnect and recover. If equipment is missing keep OPEN-HW, list the steps left and continue only independent software work.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/042.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 042.
