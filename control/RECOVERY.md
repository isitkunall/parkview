# Reusable prompts • use only when needed

## Resume in a new conversation

C — Context
We are continuing the B7 project. Read CLAUDE.md, control/MASTER.md, STATE.md and PROGRESS.csv under control, then the current decision register and latest gate evidence.

O — Objective
Reconcile the recorded baseline with the actual files. Identify the next eligible ID and its prerequisites. Do not change code or infer completion from chat.

S — Style
Compact handover table with revision and paths.

T — Tone
Precise and conservative.

A — Audience
The incoming student developer.

R — Response Format
Return confirmed state, conflicts, missing files, last verified gate and next prompt filename. Check that every dependency has current evidence. On mismatch stop and give the smallest reconciliation step.

## Repair a failed check

C — Context
Read the active failed task in control/STATE.md, its evidence, source changes, acceptance criteria and approved contracts.

O — Objective
Reproduce the recorded failure in isolation. Repair only its root cause. If the contract itself is wrong, stop and use change review.

S — Style
Minimal diff, deterministic regression test, no unrelated refactor.

T — Tone
Diagnostic and evidence-based.

A — Audience
The feature owner and QA reviewer.

R — Response Format
Show failing input, expected and actual behaviour, cause, changed files and exact rerun output. Confirm the reproducer now passes and run affected earlier checks. Preserve original evidence, update tracker, reopen invalidated dependents and rerun the gate before moving on.

## Review a scope or contract change

C — Context
Read the latest team request, approved baseline, trace matrix and dependency map.

O — Objective
Prepare a decision record for only the proposed change. Identify downstream requirements, migration needs, tests, UI, hardware and rollback impact. Do not implement it.

S — Style
Use a before/after table and ordered retest list.

T — Tone
Neutral and clear on costs.

A — Audience
The team approving the baseline.

R — Response Format
Return decision ID, alternatives, affected prompt IDs, risks and a recommended decision. Verify no affected dependency is omitted. Mark pending until approval. Once approved update the baseline and reopen affected rows before resuming.
