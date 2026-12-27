# Availability and timing

Task 008 • snapshot `S-008` • approved in R1, 2026-12-26

## 1. Four separate facts about a bay

|Fact|Values|Comes from|
|---|---|---|
|**Observation**|vacant, occupied, uncertain|Latest published batch|
|**Observation health**|fresh, stale, missing|Capture time and the clock|
|**Allocation**|none, held, active|Visitor actions|
|**Block**|yes, no|Operator|

A failed batch is shown as a warning. It does not cancel the last good batch, which simply runs out at its normal time.

## 2. Times

|Name|Rule|Value|
|---|---|---|
|`capture_time`|When the image was taken|From the image source|
|`processed_time`|When analysis finished|Never used for freshness|
|`valid_until`|capture_time + interval + 2 min|7 min, or 12 min at the 10-minute interval|
|`hold_expires`|Hold start + 5 min|5 min|
|`departure`|Check-in + stay; extension adds to it|Stay 15–240 min, default 60|
|`orange_from`|departure − 10 min|10 min|
|`recheck_after`|Time of the latest event that made old evidence unusable|See section 4|

**Boundary rule:** a period includes its start and excludes its end. Something valid until 11:07:00 is valid at 11:06:59 and not valid at 11:07:00.

**Clocks:** store UTC, show Indian time (IST). Live mode uses the server clock. Replay uses a simulated clock that moves only when the operator advances it, and every screen says **"Replay – simulated time"**. The original recording time is kept separately. If the clock moves backwards by more than 5 seconds in live mode, publication pauses and availability becomes unknown.

## 3. One rule for offering a bay

A bay is **offerable** only if all are true:

1. The latest batch is fresh: `now < valid_until`
2. The observation is vacant
3. `capture_time > recheck_after`, or no recheck is pending
4. No held or active allocation
5. Not blocked, and an ordinary bay anyone may use
6. Reachable from the entrance

The sign, phone, route and hold action all use this rule.

## 4. When a newer image is needed

These events set `recheck_after` to the event time: hold cancelled, hold expired, bay released, bay reported taken, block removed. It never moves backwards.

Only an image **captured strictly after** that time counts. An older image processed late does not. An uncertain result does not clear it either.

## 5. What the screen shows

Use the **first** matching row. Each bay therefore has one state and is counted once.

|#|Condition|Label|Colour and icon|Offered?|
|---|---|---|---|---|
|1|Blocked or restricted|Closed|Grey, bar|No|
|2|Held, `now < hold_expires`|Held|Blue, clock|No|
|3|Active, `now ≥ departure`|Overdue|Dark red, exclamation|No|
|4|Active, `now ≥ orange_from`|Ending soon|Orange, hourglass|No|
|5|Active, earlier|In use|Red, car|No|
|6|No batch yet|No data|Grey outline, dash|No|
|7|Batch stale|Out of date|Grey dashed, crossed clock|No|
|8|Recheck pending|Waiting for new image|Grey-blue, camera|No|
|9|Uncertain|Uncertain|Purple, question mark|No|
|10|Occupied|Occupied|Red, car|No|
|11|Vacant, but not reachable|Closed|Grey, bar|No|
|12|Vacant|**Available**|Green, tick|**Yes**|

A held time that has passed is treated as expired immediately, even before clean-up runs. The bay then matches row 7 or 8, or a later row if a newer image already exists.

**Sub-labels for an active stay.** These describe differences without guessing who parked:
- No image since check-in, or stale: "Not yet seen by camera"
- Latest image after check-in shows vacant: "Camera shows empty"
- Occupied without a timer (row 10): "Departure time unknown"

**Orange means the visitor's own estimate is close.** It is not a camera prediction. An extension moves `departure`, so the bay returns to red if the new orange time is still ahead.

## 6. Closing a stay

- The visitor releases it, then a newer vacant image is needed.
- If the visitor forgets: after `departure`, **two consecutive published batches**, both captured after `departure`, must show vacant. The system then closes the stay and the second image makes the bay offerable.
- Time alone never frees a bay. A vacant image before `departure` only shows a sub-label.

## 7. What the whole site shows

|Condition|Sign says|
|---|---|
|Facility closed|"Closed"|
|No fresh batch|**"Availability unknown"**, no count, drive with care|
|Fresh, one or more offerable|"N spaces available" with zones|
|Fresh, none offerable, and every bay is held, in use, occupied or closed|**"Full"**|
|Fresh, none offerable, but some bays are uncertain or waiting|**"No spaces confirmed"**|

## 8. Accepting batches

|Situation|Result|
|---|---|
|Same image again|Ignored, first result kept|
|Older capture than the current batch|Saved as history, not published|
|Capture more than 5 s in the future|Rejected|
|Failed or interrupted|Marked failed; nothing published|
|Wrong layout version|Rejected|
|Newer and valid|Replaces the current batch in one transaction|

## 9. Worked example: bay A03, 5-minute interval

|Time|Event|A03 shows|Offered|
|---|---|---|---|
|10:00:20|Image from 10:00:00: vacant|Available until 10:07:00|Yes|
|10:02:00|Phone 1 holds it until 10:07:00|Held|No|
|10:06:00|Check-in, 30 min, departure 10:36:00|In use, not yet seen|No|
|10:10:20|Image: occupied|In use|No|
|10:26:00|Orange time|Ending soon|No|
|10:28:00|Extended 15 min, departure 10:51:00|In use|No|
|10:41:00|Orange time again|Ending soon|No|
|10:51:00|Time reached|Overdue|No|
|10:55:20|Image: occupied|Overdue|No|
|10:58:00|Visitor releases|Waiting for new image|No|
|10:59:00|Late image from 10:57:00: vacant|Waiting for new image|No|
|11:00:20|Image from 11:00:00: vacant|**Available** until 11:07:00|**Yes**|
|11:05:20|Batch fails|Available, with warning|Yes|
|11:06:59|One second before limit|Available|Yes|
|11:07:00|Limit reached|Out of date|No|
|11:07:01|One second after|Out of date|No|

The same boundary applies to holds and departure: at exactly `hold_expires` the hold has ended, and at exactly `departure` the stay is overdue.
