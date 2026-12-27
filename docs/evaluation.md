# Detection results on unseen days

Tasks 060 and 061 • 2026-12-27 • **PKLot photos, camera UFPR05, Brazil.** They do not describe a Bengaluru car park.

## Main findings
1. **All four targets are met over the three days together.**
2. **The sunny day alone fails two targets.** The method is not reliable in low sun and deep shadow.
3. **Sending drivers to one exact bay fails too often**, so the phone page now guides to a zone (D-013).
4. **Use the 5-minute interval.** It is better than 10 minutes, but does not solve finding 3.

## Detection
420 photos, 10 bays, 4,200 labelled observations, none unusable, no photo rejected. The settings were frozen before these days were opened (`def4b7ff7e77`), and were not changed afterwards.

|Truth|Said vacant|Said occupied|Said uncertain|Total|
|---|---|---|---|---|
|Vacant|1,337|7|48|1,392|
|Occupied|**44**|2,547|217|2,808|

|Measure|Target|Result|Likely range|
|---|---|---|---|
|Vacant precision|≥ 95%|**96.8%** (1,337 of 1,381)|92.1–99.4%|
|Occupied bays wrongly offered|≤ 2%|**1.6%** (44 of 2,808)|0.3–3.4%|
|Coverage|≥ 85%|**93.7%** (3,935 of 4,200)|91.7–95.5%|
|Vacant bays found|≥ 80%|**96.0%** (1,337 of 1,392)|93.3–98.0%|

The range comes from resampling blocks of 12 photos, about an hour each. **For the first two measures it crosses the target**, so three days do not prove that the targets would be met on other days.

|Day|Vacant precision|Wrongly offered|Coverage|Vacant found|All targets|
|---|---|---|---|---|---|
|15 March, cloudy|98.8%|0.2%|97.7%|95.9%|Yes|
|13 April, rainy|100.0%|0.0%|93.7%|97.8%|Yes|
|15 April, sunny|78.5%|3.5%|89.5%|86.0%|**No**|

## The errors
- 41 of the 44 wrong offers are in three bays on 15 April: A01 (21), A03 (17) and B03 (3). The others are A05 (1) and A02 on 15 March (2).
- They come in runs: the same parked car is missed photo after photo. A03 was wrong from 07:20 to 08:45.
- The photos show dark cars on dark ground in low morning sun or strong midday shadow. The pilot had already warned about dark cars.
- A01 is also the bay closest to the entrance, so a mistake there reaches many drivers.

**What would help:** a camera angle with less shadow, painted or lighter bay floors, own footage, and then a new method test with new unseen days. These three days cannot be used as unseen again.

## Five or ten minutes
One driver arrives at every photo time, just before a new photo would be shown. **This is close to the worst case.** Real labels exist only every 5 minutes. Both intervals use the same 417 arrivals.

|Measure|5 minutes|10 minutes|
|---|---|---|
|Drivers sent to a bay|262|263|
|**Found it taken**|**23.7%** (62)|**28.5%** (75)|
|• a car came after the photo|34|47|
|• the photo was read wrongly|28|28|
|Truly vacant bays that were offered|92.9%|90.8%|
|No usable photo|3|5|
|Photo checks per hour|12|6|

|Day, found it taken|5 minutes|10 minutes|
|---|---|---|
|15 March, cloudy|33.9% (19 of 56)|42.4% (25 of 59)|
|13 April, rainy|2.2% (3 of 136)|3.0% (4 of 135)|
|15 April, sunny|57.1% (40 of 70)|66.7% (46 of 69)|

One check takes about 25 ms, so twelve an hour cost under a second. Cost is no reason to choose 10 minutes.

**One real case:** on 15 March, B02 was empty at 07:10. A car was there at 07:15. The 5-minute display already shows the car. The 10-minute display still offers B02 until 07:20.

**Turnover seen in the labels:** a vacant bay was taken within 5 minutes in 66 of 1,377 cases (4.8%) and within 10 in 115 of 1,363 (8.4%). The bay closest to the entrance is taken more often than this average.

## Exact bay or zone

|Age of the photo|Exact bay is taken|Zone has no free bay|
|---|---|---|
|0 min, reading errors only|10.9% (29 of 266)|9.4%|
|5 min|23.7% (62 of 262)|18.3%|
|10 min|31.3% (81 of 259)|22.8%|

The rule fixed before the study says: more than 10% failed guidance means guiding to a zone. It applies at every age. **Zone guidance is better, but it also fails more than 10% after 5 minutes.** Drivers must always look for themselves.

## Files
[Report](../evidence/data/060-unseen.json) • [every prediction](../evidence/data/060-predictions.csv) • [delay summary](../evidence/data/061-delay.json) • [every arrival](../evidence/data/061-arrivals.csv)

Laptop: i5-1155G7. Median 24.9 ms and 95% within 29.1 ms per photo.
