# Design approval request: revision R1

Task 019 • 2026-12-26 • **Status: APPROVED 2026-12-26 for the whole team** • R1 fingerprint `54fcca0d0f6e`

Start with [PRD.md](PRD.md). It links to every other design document.

## What you would be approving

1. **System:** a laptop demo with 10 bays, an entrance screen, a QR phone page and a separate ESP32-CAM test.
2. **Detection:** simple OpenCV first, and a ready-made detector only if the first method misses its targets.
3. **Timing:** a new image every 5 minutes; advice disappears 7 minutes after the image was taken.
4. **Bookings:** a 5-minute hold inside our app and a pending request for later visits. **Neither guarantees a space.**
5. **Results:** distance is the main result, and CO₂ is only an estimate.
6. **Software:** Python, Flask, OpenCV and SQLite, on a private Wi-Fi network only.

Approval allows coding to start at task 021 after gate 020. It does **not** approve filming, buying parts, public hosting or any claim about results.

## Please look at these points

|Point|Why it matters|
|---|---|
|45 of the 46 requirements are must-haves|They come from the brief, but may be too much for the time available|
|The Pi question is unanswered (D-002)|If the guide insists on a Pi, parts of the design change|
|There is no footage or filming permission yet (D-004)|Without it there is no real accuracy result|
|The estimated CO₂ effect is a few grams per trip|The environmental result may be small or negative|
|Prices are missing|Sellers' pages could not be read|
|Two back-to-back rows need a high camera|The first pilot must check this|

## What was checked

|Check|Result|
|---|---|
|A03 timeline against the rules|16 of 16 rows match|
|Offer rule over 6,144 combinations|No disagreement|
|Routes, ties and closed lanes|Match the layout document|
|Database rules in a temporary database|Eight at once for one bay: one winner; nine bad entries refused|
|Requirement links|46 of 46 have a design, task and test|

These were paper checks with temporary scripts. **The application has not been built or tested.**

## How to answer

|Reply|Effect|
|---|---|
|"I approve design R1"|Recorded in control/DECISIONS.md with your name and date; gate 020 runs next|
|"Change …"|The change is made as R2 and approval is asked again|
|"Not yet"|Everything stays as it is|

If you answer for the whole team, please say so. Faculty and hardware questions are tracked separately and are not settled by this approval.
