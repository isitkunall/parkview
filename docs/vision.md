# Computer vision experiment

Task 010 • snapshot `S-010` • approved in R1, 2026-12-26 • metrics are in [metrics.md](metrics.md)

## 1. Methods compared

|Point|Fixed bay areas with OpenCV|Pretrained vehicle detector|
|---|---|---|
|Idea|Measure texture and edges inside each marked bay. A car adds edges; bare floor is smoother|Find vehicles, then see which bay each one stands in|
|Strength|Fast, explainable, close to the original topic|Handles varied cars and floors better|
|Weakness|Shadows, wet floor, markings, dark cars|Heavier; misses small or hidden cars; depends on training data|
|Training|None|None, uses published weights|

**Start with the OpenCV baseline. Fall back to YOLOX-S.**

- **Thresholding** separates light from dark. It helps on an even floor and fails when a shadow looks like a car. We use the *adaptive* form, which compares nearby pixels.
- **Hough transform** finds straight lines. It can help place bay markings once, during setup. It does not decide occupancy, because parked cars hide the lines.
- **YOLOX-S** in the OpenCV model collection is Apache 2.0 licensed, with a listed AP of 0.405 on COCO 2017 ([source](https://github.com/opencv/opencv_zoo/tree/main/models/object_detection_yolox)). That score is for general objects, **not parking**. Ultralytics YOLO is AGPL-3.0 ([source](https://github.com/ultralytics/ultralytics)), a stricter licence, so we avoid it.

**Switch when:** after at most two tuning rounds, the baseline misses vacant precision of 95% or coverage of 85% on calibration sessions. Compare both methods on the same calibration images. If both fail, record it, improve the camera position, and do not build reservations on it.

No model training.

## 2. Steps for one still

1. **Check the file:** type, size, decodes, 1280 × 720, unique, not from the future.
2. **Check the view:** match fixed background features to the reference image. Accept an average shift of up to 8 pixels; otherwise reject the whole image.
3. **Check quality:** reject if too dark or blurred.
4. **Prepare:** greyscale, light smoothing, local contrast correction.
5. **Score each bay:** cut out the bay polygon with a 10% inner margin. Combine edge density and adaptive-threshold density, each compared with that bay's empty reference.
6. **Decide with a gap:** score ≤ `t_low` is vacant; score ≥ `t_high` is occupied; **anything between is uncertain**.
7. **Publish** ten results together, with reasons.

The score is a **diagnostic number, not a probability**. It must never be shown as "95% sure".

`t_low`, `t_high`, darkness and blur limits are set only on calibration sessions in 034.

**Detector rule, if used:** take car, motorcycle, bus and truck boxes. A bay is occupied if the lower part of a box covers enough of it, vacant if no box comes near and the bay is clearly visible, otherwise uncertain.

## 3. Clips

- For batch time T, take five frames at T−4, −3, −2, −1 and 0 seconds. **Never use a later frame.**
- Use the frame times stored in the file, not frame number × speed, because phone clips can have a variable rate.
- Vacant or occupied needs at least 4 of 5 frames to agree. Otherwise uncertain.
- Fewer than four usable frames: the batch fails.
- Never mix frames from different batches or recordings.
- `capture_time` is the time of the newest frame used.

**Example, clip:** a car turns into B03 at T−2. Frames read vacant, vacant, uncertain, occupied, occupied. Four do not agree, so **B03 is uncertain**, not vacant. The next batch reads occupied.

**Example, still:** A03 scores 0.12, `t_low` is 0.25 and `t_high` is 0.45 (hypothetical). Result: vacant. A score of 0.33 is uncertain.

## 4. Difficult situations

|Problem|Treatment|
|---|---|
|Shadow or wet floor|Local contrast correction; middle scores become uncertain|
|Low light|Reject the image if the calibrated limit is missed|
|Bay hidden by a car, pillar or person|Mark that bay uncertain. A bay always hidden is excluded from the layout|
|Car across two bays|Both occupied if both are covered; a small overlap makes that bay uncertain|
|Moving car|Frames disagree, so uncertain|
|Camera moved|Reject everything until the layout is redone|
|Broken file|Batch fails; the old result expires normally|
|One bad bay|Only that bay is uncertain; the others continue|

## 5. Images and labels

|Source|Use|Status|
|---|---|---|
|**Our own fixed-view recording**|Main result|**Not available. Needs permission (D-004)**|
|**Tabletop model with toy cars**|Test the process, clips and demo|Can be made without site permission. Never presented as a real car park result|
|[PKLot](https://web.inf.ufpr.br/vri/databases/parking-lot-database/): 12,417 images at 1280 × 720, sunny, cloudy and rainy, CC BY 4.0|Check the method on real cars|Outdoor lots in Brazil. 4.6 GB. Credit the authors|

**Camera:** as high as permitted, looking down along the double row of bays so the front row does not hide the back row. Lock the position, focus and exposure if possible. Record empty, partly full and full scenes.

**Recording plan:** at least 6 sessions, 3 for calibration and 3 unseen, 30–60 minutes each. Also note the real state **every minute**, so 5 and 10 minute intervals can be compared fairly.

**Privacy:** film from an angle that avoids faces and plates, blur what remains before sharing, and keep originals private.

## 6. Preventing leakage

- Split by session before tuning. Store the split list with file hashes.
- Unseen sessions stay in a separate folder and are opened once, after the settings are frozen in 034.
- An empty reference image must come from a calibration session or setup, never from an unseen session.
- Duplicate or nearly identical files may not appear on both sides.

## 7. Linking the image to the map

The layout file gives every polygon a bay ID such as `A03`. The same ID is used on the map, route, database and screens. A new camera position means a new layout version. Results made with another version are rejected.
