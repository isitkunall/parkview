# Five-minute demo and viva

Task 074 • 2026-12-27 • uses real PKLot photos and one clip made from a photo

**Say this first:** "These are stored photos from Brazil at simulated times. This is not a live car park."

## Before you start (10 minutes)

- [ ] Hotspot on. Laptop and two phones connected. See [phone-setup.md](phone-setup.md)
- [ ] `scripts\start.ps1` shows READY
- [ ] Sign on the projector, operator page on the laptop
- [ ] Reset the replay: type RESET
- [ ] Scan the QR once with each phone
- [ ] Laptop charger connected, sleep turned off

## Script

|Time|Do|People see|
|---|---|---|
|0:00|State the question: can occasional photos help drivers find a bay?|"Replay – simulated time"|
|0:30|**Next snapshot**|9 spaces, zones A 4 and B 5, image time 10:00|
|0:50|Add `media\demo-clip.mp4`, type Clip, time **09:59:45**. Press **Check**|Checked, saved as history because 10:00 is newer|
|1:20|**Next snapshot** three times|2 spaces: A05 and B05|
|1:40|Phone 1 scans the QR, stays 15 minutes, holds|A05 held, route on the map|
|2:00|Phone 2 holds. Open the phone page on the laptop|B05, then **Full** for the third person|
|2:20|Phone 2 cancels. Phone 1: **I have parked**|In use until 10:30|
|2:35|**Next snapshot**. Phone 1: **Refresh**|Orange, "Ending soon". Extend by 15|
|2:55|**Next snapshot**: the camera has moved|"Latest update failed". The old count keeps its own time|
|3:15|**Next snapshot**|Recovered, 1 space|
|3:30|Phone 1: **Leave now**|A05 is "Waiting for new image", **not green**|
|3:45|**Next snapshot**, twice|First another car in A05, then green|
|4:10|Turn the hotspot off and on|"Connection lost" on the sign|
|4:30|Show [evaluation.md](evaluation.md) and [environment.md](environment.md)|The good and the bad results|

**Again:** type RESET. The added clip stays, so only press **Check** for it.

## If something fails

|Problem|Do this|
|---|---|
|Phones cannot connect|Open the phone page in two browser windows. **Say that no phone scan was shown**|
|The program stops|Start it again. The worker may wait up to a minute|
|No projector|Use the laptop screen|
|No ESP32-CAM|Say that this test is still open|
|Nothing works|Use the pictures in `docs\images`, and say that they are pictures|

## Likely questions

|Question|Short answer|
|---|---|
|How good is detection?|Over three unseen days: 96.8% precision, 1.6% of occupied bays wrongly offered. **On the sunny day: 78.5% and 3.5%**|
|Why did the sunny day fail?|Dark cars on dark ground in low sun show few edges|
|Why not fix it?|Those days were our final test. Changing settings after seeing them would be unfair|
|Does it save fuel?|We cannot say. The median saving was zero, and we measured no real distance|
|Why guide to a zone?|23.7% of drivers sent to one exact bay would find it taken. Our limit was 10%|
|Why 5 minutes?|At 10 minutes this rises to 28.5%. One check takes about 25 ms|
|Why is a bay not green after someone leaves?|The car may still be there. We wait for a newer photo|
|Can two people hold one bay?|No. The database allows one owner. We tried 20 at the same time|
|Can you guarantee a space?|No. There is no gate|
|Why OpenCV and not a neural network?|It met the targets we set before the test. A learned detector is the next step for dark cars|
|Why no Raspberry Pi?|The laptop checks the photos. The ESP32-CAM is planned to take them. **Add the guide's reply here**|
|Is this new?|No. Detection and booking exist already. We studied how old information misleads drivers|
|Whose photos are these?|PKLot, a public Brazilian set, CC BY 4.0|

## Rehearsal record

|Check|Result|
|---|---|
|Software steps, played by a script, twice from Reset|Works. About half a minute each time, without talking|
|People, five minutes, with talking|**Not done. The team must do this**|
|Two real phones scan the QR|**Not done**|
|Projector, and reading at 5 m|**Not done**|
