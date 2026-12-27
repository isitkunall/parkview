C — Context
B7 parking project · P01 Architecture and contracts · task 009. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 008, 006. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Specify allocation semantics. Create docs/allocation.md. Decide permitted minutes, arrival windows, request limits, check-in convention, conflicts, cancellation, lost token, retry and reassignment. Model a pending facility request separately from a guaranteed hold.
Documentation only. Do not write application code, tests or scaffolding.

S — Style
Use precise names, decision tables and worked examples.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
PM lead, the four-student BMSIT&M team and the reviewer responsible for a reviewed design baseline and explicit approval.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Simulate two phones taking the last bay, no-show, repeat submission and unexpected occupation. Show one winner, precise messages and no assumption of vehicle identity.
Check against the brief, earlier decisions and requirement IDs. Walk one normal and one adverse example.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/009.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 009.
