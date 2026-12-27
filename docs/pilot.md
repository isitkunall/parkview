# Detection pilot

Task 034 • 2026-12-27 • **PKLot results, camera UFPR05, Brazil.** They say nothing yet about a Bengaluru car park.

## Decision
**Keep the OpenCV method.** It met every pilot target, so the heavier YOLOX-S detector was not needed or downloaded. Settings are frozen in `layouts/demo-lot.vision.json`, fingerprint `def4b7ff7e77`.

## Results on the calibration days
439 photos, 3 dates, 4,390 bay-observations.

|Measure|Target|Round 1|Round 2, frozen|
|---|---|---|---|
|Vacant precision|≥ 95%|99.81%|100.00%|
|Occupied bays wrongly offered|≤ 2%|0.29% (5 of 1,728)|0.00% (0 of 1,728)|
|Coverage|≥ 85%|99.57%|98.31%|
|Vacant bays found|≥ 80%|99.59%|97.71%|

|Round 2|Said vacant|Said occupied|Said uncertain|
|---|---|---|---|
|Truly vacant|2,601|5|56|
|Truly occupied|0|1,710|18|

**These figures flatter the method**, because the settings were chosen on the same photos. The zero is partly by design: the limit sits just below the lowest car seen.

## Fairer check: tune on two dates, test on the third

|Date left out|Wrongly offered|Vacant found|Coverage|All targets|
|---|---|---|---|---|
|23 Feb, sunny|0.00%|96.91%|97.40%|Met|
|5 Mar, part rainy|0.00%|98.58%|99.93%|Met|
|**9 Mar, cloudy**|**2.46% (6 of 244)**|98.37%|98.50%|**Not met**|

All six errors are one dark car in A03 between 08:25 and 09:05.

## Known weakness
A dark, matte car on dark ground in cloudy light shows few edges, so the bay can look empty. Round 2 lowered the vacant limit so that every known case becomes uncertain. A darker car could still be missed. A driver must always be told to check the bay.

## What was tuned
1. **Round 1:** compared 8 settings. Extra contrast correction made results worse, so it was left out. The adaptive threshold already compares nearby pixels.
2. **Round 2:** vacant limit moved from 0.341 to 0.220, 5% below the lowest occupied score. No rounds remain.

## Speed
On the i5-1155G7 laptop: median 42.5 ms and 95% within 66 ms per photo, after loading the file. Target is 20 s for a whole batch.

## Unseen days
15 March, 13 April and 15 April are **not measured yet**. They will be opened once, in task 060. No setting may change because of them.

Raw reports: [round 1](../evidence/data/034-calibration-round1.json), [round 2](../evidence/data/034-calibration-round2.json).
