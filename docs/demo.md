# Five-minute demo and viva

Tasks 074, 095 and 101 • 2026-12-27 • uses real PKLot photos and one clip made from a photo

**Say this first:** "These are stored photos from Brazil at simulated times. This is not a live car park."

## Before you start (10 minutes)

- [ ] Hotspot on. Laptop and two phones connected. Phone link set: see [phone-setup.md](phone-setup.md)
- [ ] `scripts\start.ps1` shows READY and a **Phones:** link
- [ ] Sign on the projector, press **Full screen**. Staff overview on the laptop
- [ ] Overview → **Start again**, type RESET
- [ ] Scan the QR once with each phone
- [ ] Laptop charger connected, sleep turned off

## Script

|Time|Do|People see|
|---|---|---|
|0:00|Open the homepage. Ask: can occasional photos help drivers find a bay?|The homepage: garage, phone, ticket and sign. The search strip shows the car park|
|0:25|Overview: **Next snapshot**|Sign: 9 spaces, A 4 and B 5, image time 10:00|
|0:40|Open **Vision**|The photo with ten outlines, and a score for each bay|
|1:00|Vision: add `media\demo-clip.mp4`, type Clip, time **09:59:45**. Press **Check**|"Checked, history only", because 10:00 is newer|
|1:25|Overview: **Next snapshot** three times|2 spaces: A05 and B05|
|1:40|Phone 1 scans the QR, taps **A05** on the map, 15 minutes, **Hold A05**|A pass with a QR and a code|
|2:00|Phone 1: **Navigate to A05**|The way from the entrance to A05|
|2:15|Laptop: **Scan a pass**, scan the pass or type its code|"Valid pass, A05". Leave **Confirm check-in** alone here, because Phone 1 confirms by itself at 2:50|
|2:35|Phone 2 holds a space. Open the car park on the laptop|B05, then **Full** for the third person|
|2:50|Phone 2 cancels. Phone 1: **I have parked in A05**|In use until 10:30|
|3:05|**Next snapshot**|Phone 1 changes by itself to "Ending soon". Extend by 15|
|3:20|**Next snapshot**: the camera has moved|"Latest update failed". The old count keeps its own time|
|3:35|**Next snapshot**|Recovered, 1 space|
|3:45|Phone 1: **Leave now**|A05 is "Waiting for new image", **not green**|
|4:00|**Next snapshot**, twice|First another car in A05, then green|
|4:20|Open **Technology**|The good and the bad results|

A phone brings in a new result within 30 seconds. Press **Refresh** to see it at once.

**Again:** Start again, type RESET. The added clip stays, so only press **Check** for it.

## If something fails

|Problem|Do this|
|---|---|
|Phones cannot connect|Open the car park in two browser windows. **Say that no phone scan was shown**|
|The camera does not read the pass|Type the code under the QR|
|The program stops|Start it again. Bookings stay. The checker may wait up to a minute|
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
|Why guide to a zone before a hold?|23.7% of drivers sent to one exact bay would find it taken. Our limit was 10%|
|Why 5 minutes?|At 10 minutes this rises to 28.5%. One check takes about 25 ms|
|Why is a bay not green after someone leaves?|The car may still be there. We wait for a newer photo|
|Can two people hold one bay?|No. The database allows one owner. We tried 20 at the same time|
|Can you guarantee a space?|No. There is no gate|
|What is in the pass QR?|Only a link with a code. Another person who opens it sees no booking details|
|Does the route follow the car?|No. It is a drawn guide from the entrance|
|Is Galleria or Orion connected?|No. They are shown as places, marked "Not connected"|
|Why OpenCV and not a neural network?|It met the targets we set before the test. A learned detector is the next step for dark cars|
|Why no Raspberry Pi?|The laptop checks the photos. The ESP32-CAM is planned to take them. **Add the guide's reply here**|
|Is this new?|No. Detection and booking exist already. We studied how old information misleads drivers|
|Whose photos are these?|PKLot, a public Brazilian set, CC BY 4.0|

## Rehearsal record

|Check|Result|
|---|---|
|Software steps, played by a script, twice from Reset|See evidence/095.md|
|People, five minutes, with talking|**Not done. The team must do this**|
|Two real phones scan the QR|**Not done**|
|Projector, and reading at 5 m|**Not done**|
