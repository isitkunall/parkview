# Users, value and what would prove us wrong

Task 003 • snapshot `S-003` • sources `S1`–`S18` are in [local.md](local.md)

## 1. Problem

Drivers entering a small car park often cannot see which aisle has an empty bay. A camera image taken every few minutes could help, but it is always slightly old. **Our question: does guidance from an image that is several minutes old still reduce searching, and when should we stop trusting it?**

## 2. Who needs what

|User|Need|Today|Our answer|Limit we must state|
|---|---|---|---|---|
|Walk-in driver with a phone|Which way to go, now|Searches aisle by aisle, or follows whatever signs exist|Sign, QR page, short hold, route|Another car can still take the bay|
|Walk-in driver without a phone|A clear direction at the entrance|As above|Zone arrow and count on the sign|Zone only, no hold|
|Visitor planning ahead|Some idea before leaving|The airport sells reserved spaces [S9]; mall booking is unknown|A pending request, checked on arrival|**Not a guaranteed space**|
|Operator (a student in the demo)|Load images, run a batch, handle faults|Unknown at the malls studied|Restricted operator page|Never shows footage publicly|
|Faculty and examiners|Clear method, evidence and limits|Review 1 slides promise more than was tested|Measured, simulated and estimated results kept separate|Small lot, small sample|

## 3. Alternatives

|Option|Strength|Weakness for our case|
|---|---|---|
|Sensor in every bay (type reported at Orion, 2013 [S7])|Knows each bay directly|One device per bay; excluded by our scope|
|Gate-controlled booking (airport [S9])|Can really reserve a space|Needs barriers and number-plate reading; both excluded|
|Street parking app and boards [S16]|Wide coverage|Current operation unknown; roadside, not inside a car park|
|Staff directing cars|Flexible, needs no technology|Cost; quality varies|
|**One camera, periodic images, age shown**|One device covers many bays; laptop only|Information is old between images; blocked views|

A 2022 study in an open lot in Borlänge, Sweden, tracked 316 drivers with a thermal camera. For drivers who did not take the best route, the mean distance was 2.7 times the mean best distance ([Paidi et al., 2022](https://www.mdpi.com/2071-1050/14/7/3742)). It also estimated CO₂. So measuring search distance and CO₂ in one lot is **not new**, and slide 7 needs correcting. The result is from one Swedish lot and cannot be applied to Bengaluru.

## 4. The one benefit we will test

> **Age-aware guidance:** showing how old the information is, and hiding it once it passes a fixed limit, sends fewer drivers to occupied bays than showing the last known result without a limit.

|Claim|Baseline|Measure|Affected user|Disproved if|
|---|---|---|---|---|
|V-1 Age limit prevents wrong directions|Same system without a limit|Share of guided arrivals finding the bay occupied|Walk-in driver|Rate is not lower, or offers fall so much that fewer drivers are successfully guided overall|
|V-2 Guidance reduces searching|Fixed unguided search rule|Paired difference in metres driven|Walk-in driver|Median saving is zero or negative|
|V-3 Images are good enough|Human labels|Vacant precision and coverage|All|Targets in [metrics.md](metrics.md) missed on unseen sessions|
|V-4 Requests help planning without misleading|No request option|Users who correctly answer "is a space guaranteed?"|Advance visitor|More than 1 in 5 testers think it is guaranteed|

V-4 needs at least five testers. Below that, report comments only.

## 5. When guidance makes things worse

Using the schematic in [layout.md](layout.md), where the entrance leads to a junction with Zone A left and Zone B right:

- The last image shows A05 empty and Zone B is not recommended. A car takes A05 one minute later. B01 is empty.
- **Guided:** entrance to A05 is 22 m, then out, around and to B01: 6 + 20 + 4. **Total 52 m.**
- **Unguided driver who turns right first:** entrance to B01. **Total 12 m.**
- Guidance cost this driver **40 m extra**. This trial stays in the results.

There is also a zero case: if the driver would have turned towards the right zone anyway, guidance saves nothing.

**With only one aisle, guidance to the nearest empty bay saves no distance at all**, because the driver passes that bay anyway. The study layout therefore needs two aisles. This is a limit on where our idea is useful.

## 6. When we would change direction

- More than 10% of guided arrivals find the bay occupied: switch from bay guidance to **zone guidance**.
- Median saving is zero or negative: report it, and present the project as a detection and data-age study.
- Detection targets still missed after the fallback method: stop reservation work and show detection only.
