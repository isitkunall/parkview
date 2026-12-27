# Test and delivery plan

Task 018 • snapshot `S-018` • approved in R1, 2026-12-26 • links from requirement to test are in [trace.csv](trace.csv)

This is the plan. Results are in [trace.csv](trace.csv) and `evidence/`.

## 1. How we test

|Level|Tool|Data|
|---|---|---|
|Rules|pytest with a controlled clock|Made-up cases|
|Service and database|pytest with a real temporary SQLite file|Test mode only|
|Browser|Playwright, two separate sessions|Test mode|
|Vision|Evaluation script|Calibration, then unseen sessions|
|Physical|Checklist with photos and times|Board, phone, projector|

Each test run creates and deletes its own folder. Tests refuse to start on a live or replay database.

## 2. Tests

|ID|What is tested|Expected|
|---|---|---|
|T-01|Known empty, occupied and hidden bay images|Correct state; hidden is uncertain; same result twice|
|T-02|Clip with an arrival; short, empty and variable-rate clips|No later frame used; bad clips fail clearly|
|T-03|Shifted, dark, blurred and partly blocked images|Whole view or that bay rejected; never offered|
|T-04|5 and 10 minute schedule, restart, long job, second worker|One batch per interval|
|T-05|Interrupted, repeated, late and failed batches|No partial result; newer result kept|
|T-06|All state combinations and exact time limits|Matches states.md, including one second either side|
|T-07|Sign, phone and hold at one version|Same offerable bays|
|T-08|Full, none confirmed, unknown, closed|Four different messages|
|T-09|Sign at 1366 × 768 and 1920 × 1080; five readers at 5 m|No scrolling; all read correctly|
|T-10|Decode QR; loopback address; changed Host header|Correct page; other two refused|
|T-11|Phone page at 320 and 390 px, 200% text|No sideways scroll or lost control|
|T-12|Zone chosen from the sign without a phone|Correct zone|
|T-13|Tie, closed lane, unreachable, no vacancy, after a taken bay|Matches layout.md; map equals text|
|T-14|Two phones, last bay, 50 repeats; retry with the same key|Exactly one winner each time; no duplicate|
|T-15|Cancel twice, hold expiry, restart, old image after expiry|Not offered until a newer vacant image|
|T-16|Check-in valid, late, repeated, by another person; orange and overdue|Exact boundaries; never freed by time|
|T-17|Extend valid, 4, 121, over 360 total, old version, another person|Only valid one changes the time|
|T-18|Release twice; late older image; newer occupied; newer vacant|Only the last one allows a new hold|
|T-19|Forgotten release: one, then two vacant images after departure|Closes on the second only|
|T-20|Taken bay with, without and with a contested alternative|One active bay at most; never the reported bay|
|T-21|Request: past, too soon, over 24 h, wrong stay, cancel, code|Limits applied; never changes the count|
|T-22|Redeem early, valid, late, twice, with no space, against a direct hold|One hold at most; no-space keeps it pending|
|T-23|Second site: holds, counts, links, unknown site|No crossing; no fallback|
|T-24|Operator import, run, history, close bay; public user tries each|Works for operator, refused otherwise|
|T-25|Replay next, double click, reset; compare two runs|Same results; live data untouched; labelled|
|T-26|Device: valid, repeated, altered, future, old, interrupted|As in device.md|
|T-27|Real board bench test|Two captures and one recovery, or OPEN-HW|
|T-28|Unseen-session detection report|Counts add up; every target reported, met or not|
|T-29|5 against 10 minutes on the same events|Detection error and later change separated|
|T-30|Paired trials; one checked by hand|A05 then B01 is 52 m; direct B01 is 12 m|
|T-31|Fuel and CO₂ calculation, zero and negative values|Matches metrics.md; no double counting|
|T-32|100 holds and 100 reads with 20 clients; 20 batches|Times and memory reported against targets|
|T-33|Keyboard-only booking, contrast, focus, labels, no colour|Completes; no serious fault|
|T-34|Internet off; then server off with sign and phone open|Local assets load; advice hidden within 2 s of its limit|
|T-35|Phone sleeps past the limit, then wakes|No old green shown|
|T-36|Kill during a batch; restore a backup elsewhere|Committed data intact; old results not offered|
|T-37|Age test records; inspect logs, exports and backups|Removed on time; no private fields|
|T-38|Role table, form token, limits, wrong files, error text|All refused safely|
|T-39|Clean folder installation on Windows; missing settings|Starts from written steps; clear errors|
|T-40|No detection between batches; nothing reachable from outside|Confirmed in logs and network settings|
|T-41|Five testers asked "is a space guaranteed?"|At least four say no|
|T-42|Five-minute demo, twice from reset|Within time; same result|

## 3. Critical changes, each tested

Vacant → held (T-14) • held → active (T-16) • held → expired or cancelled (T-15) • active → extended (T-17) • active → overdue (T-16) • active → released → vacant (T-18) • overdue → closed by camera (T-19) • taken → moved (T-20) • request → hold (T-22) • fresh → out of date (T-06, T-34)

## 4. Order of work

The numbered tasks run in order. This plan has no spare weeks, so real dates matter.

|Relative weeks|Work|Checkpoint|
|---|---|---|
|Before 1|Design approval, faculty reply, media permission, board check|020|
|1–2|Setup, database, clock, access|027|
|2–4|Media, layout, detection. **Go or no-go for the project**|035|
|5–6|Batches, replay, route, device|043|
|6–7|Sign, phone, QR|049|
|7–9|Holds, stays, requests|058|
|9–10|Trials and environment study|064|
|11|Accessibility, privacy, speed, recovery|071|
|12|Package, manual, rehearsal, final audit|077|

**This is a rough 12-week plan, not a commitment.** The deadline and weekly hours are unknown. If there is less time, cut in this order: dark theme (FR-31), physical trials, then reservation extras such as advance requests, **which needs a scope change** because they are now must-haves. Never cut the detection evaluation.

**First experiment:** one fixed view, 10 bays, about 30 images, OpenCV baseline. It decides whether the camera angle works. By the rules it waits until after approval, unless the team chooses D-005 option B.

**Work that can overlap:** collecting media during 021–027; ESP32 bench work beside 036–041; sign and phone styling after 044.

## 5. Finished means
- Test result saved with version, data, command, expected and actual result.
- Failing tests are fixed at the source. Limits are never loosened to pass.
- Every gate checked by a teammate who did not do the work.
