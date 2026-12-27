C — Context
B7 parking project · P09 Release and handover · task 072. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 070, 071. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Package the local deployment. Prepare repeatable Windows installation, pinned dependencies, local launch, readiness check, access restrictions, network configuration, offline assets, stop and rollback instructions. Keep real data and secrets out of the package.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Write operator-ready instructions and versioned, reproducible evidence.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
PM lead, the four-student BMSIT&M team and the reviewer responsible for a reproducible demo and an evidence-based release decision.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Install in a fresh location. Start one scheduler, verify the configured phone URL, stop and roll back. Record actual OS tests and any unverified environment.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/072.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 072.
