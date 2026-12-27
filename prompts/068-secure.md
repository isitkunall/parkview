C — Context
B7 parking project · P08 Hardening and refinement · task 068. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 067, 064. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Review defensive controls. Audit approved trust boundaries, access matrix, dependency inventory, size limits, secret handling, session settings, cache rules and local exposure. Fix gaps using controlled local tests.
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
Replay role matrix and input boundary tests. Public users cannot mutate operator data or access footage. Record unresolved advisories and deployment restrictions.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/068.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 068.
