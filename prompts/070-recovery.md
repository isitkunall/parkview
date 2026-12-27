C — Context
B7 parking project · P08 Hardening and refinement · task 070. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 069, 064. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Prove recoverability. Handle interrupted jobs, unavailable storage, locked writes, restart, invalid configuration and lost network. Implement a consistent backup and restore procedure on disposable copies.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Report before and after evidence against agreed thresholds.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Experience lead, the four-student BMSIT&M team and the reviewer responsible for a polished release candidate.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Interrupt a batch and restore into a new directory. Verify record counts, active holds, stale suppression and integrity. Record recovery time and any data loss.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/070.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 070.
