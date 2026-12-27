C — Context
B7 parking project · P03 Media and computer vision · task 033. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 032, 027. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Reject unreliable evidence. Implement alignment, blur, occlusion and ambiguous-result checks plus approved multi-frame aggregation. Document failure reasons per scene and per bay.
Stay within this task and its integration tests. Keep unrelated work unchanged. Do not publish.

S — Style
Keep calibration, evidence and interpretation separate. Show units and input provenance.

T — Tone
Direct, evidence-led and candid about uncertainty. Distinguish expected behaviour from what you verified.

A — Audience
Vision lead, the four-student BMSIT&M team and the reviewer responsible for reproducible, measured bay observations.

R — Response Format
1. List inputs checked, decision references and scope.
2. Deliver the requested artefacts in the workspace, or complete edits and exact application instructions if chat-only.
3. Give a check table with procedure, expected result, actual result, status and evidence. Required acceptance checks follow.
Shift a view, darken an image and obscure one bay. Unreliable regions cannot be offered. Verify unaffected regions follow the approved policy.
Run the focused checks and affected earlier regressions. Verify through the real integration boundary. Record unrun checks as UNVERIFIED.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/033.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 033.
