C — Context
B7 parking project · P01 Architecture and contracts · task 010. Read CLAUDE.md, control/MASTER.md, control/STATE.md and relevant approved contracts. Check control/PROGRESS.csv and dependency evidence for IDs 005, 007, 006. Stop on a missing required input. Keep discrete 5–10 minute evidence separate from booking time.

O — Objective
Design the CV experiment. Create docs/vision.md. Compare fixed polygon features to a lightweight pretrained detector. Select pilot, fallback trigger, labelled data source, camera pose, ROI version, alignment checks, video sampling, score thresholds and abstention.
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
Show how one image and one clip produce per-bay observations. Prevent training/test leakage and future-frame use. Specify treatment of shadows, occlusion, straddling and viewpoint changes.
Check against the brief, earlier decisions and requirement IDs. Walk one normal and one adverse example.
4. For failure, isolate the cause, record a reproducer and retest in the owning task. Log evidence/010.md, update control/PROGRESS.csv and control/STATE.md with blockers and next eligible ID. Do not mark unverified work PASS. Stop after 010.
