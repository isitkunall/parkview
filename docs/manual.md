# Manual

Tasks 073, 095 and 101 • 2026-12-27 • setup is in the [README](../README.md)

## 1. Operator

![Operator page](images/operator.png)

|To do|How|
|---|---|
|Log in|Open `http://127.0.0.1:8000/operator` **on the laptop**. Phones cannot open it. The session ends after 30 minutes without use|
|Move the replay|Overview: **Next snapshot**. Simulated time moves 5 minutes|
|Start the replay again|Overview: **Start again**, then type RESET. Results and bookings are deleted; photos stay|
|See what the camera check decided|Vision: the photo with outlines, a score per bay, and the photo before|
|Add a photo or clip|Vision: choose the file, its type and the **real time it was taken**, then **Check**|
|Close a bay|Overview: choose the bay on the map or in the list, then **Close A01**. It is not offered until you reopen it|
|Check a parking pass|Scan a pass: laptop camera, a picture, or the typed code|
|Let a visitor in|After a valid check: **Confirm check-in**. The stay starts now. It works once. A pass that has ended, was cancelled or was used is refused with the reason|
|Show the QR for phones|Phone link. It also says if the link works|
|End a stay|Bookings: write a reason, then **End A01**. This is recorded|
|Delete a file|Vision: **Delete**. It also goes from the backups. Results stay|

A clip time is when the clip **started**. The last moment of the clip is checked.

**If a photo is older than the newest one, it is saved as history only.** It does not change the count.

## 2. Visitor

1. Read the sign: number of spaces, then the zone and arrow. **No phone is needed.**
2. When safely stopped, scan the QR with the phone's camera app. Or open **Scan QR** on the website and take a picture, or type the code under the QR.
   From home, use the search on the homepage: car park, date, time and stay.
3. Follow the zone and take the first empty bay. Or tap a bay marked empty, choose how long, and hold it for 5 minutes. The map marks the nearest one.
4. **Navigate** draws the way and shows the next direction. It does not follow your car.
5. Your pass has a QR and a code. Show it if staff ask.
6. After parking, press **I have parked**. When you go, press **Leave now**.

|Word|Meaning|
|---|---|
|Available|The last photo shows it empty, and nobody holds it|
|Held|Kept in the app for 5 minutes. **Another car can still park there**|
|In use, Ending soon, Overdue|A visitor's own planned time. Orange starts 10 minutes before the end|
|Occupied|The photo shows a car|
|Waiting for new image|Someone left. A newer photo must show it empty|
|Uncertain|The program could not tell. It is not offered|
|Availability unknown|The last photo is too old (7 minutes), or there is none|

**Planning ahead:** "Plan a visit" sends a request. It is not a reservation. Write down the private code if you will use another phone.

## 3. A new car park

1. Film or photograph from one fixed, high place. See [recording.md](recording.md).
2. Write a layout file like `layouts\b7-lot.json`: bays, corners in the photo, lanes and lengths. The rules are in [layout.md](layout.md), section 6.
3. Draw it on the photo and check every outline by eye:

   ```powershell
   .venv\Scripts\python.exe -m parking show-layout layouts\mine.json mine reference.jpg check.jpg
   ```

4. Write a small file of at least three fixed objects in the photo, such as a pole or a painted sign. Give each one as left, top, width and height in pixels. The program uses them to notice a moved camera. Copy the form of `layouts\b7-lot.patches.json`.
5. Label photos from at least three days, then calibrate and measure. **Use other days for the final test, once.**

   ```powershell
   .venv\Scripts\python.exe -m parking calibrate media layouts\mine.json reference.jpg layouts\mine.vision.json layouts\mine.patches.json
   ```

6. Load it with `import-layout`. The demo settings do not fit another camera view.

## 4. Problems

|Message or sign|What to do|
|---|---|
|Settings file not found|Run `init-config`|
|The database does not exist, or needs an update|Run `migrate`|
|Another worker is running, or was just closed|Wait up to a minute. If it still stops, close the other one|
|Image checks: stopped|Start with `scripts\start.ps1`|
|Failed, the camera view moved|Put the camera back. If the new place is right, make a new layout|
|Failed, the picture is too dark, too bright or blurred|Take a new photo|
|Failed, this car park has no detection settings|Load the layout with `--vision`|
|Connection lost|Check the hotspot. Old advice hides by itself|
|This page is out of date|Reload it|
|No QR on the sign, or "address has changed"|Run `python -m parking phone`, then restart. See [phone-setup.md](phone-setup.md)|
|Staff pages say they open only on the laptop|Use `http://127.0.0.1:8000/operator` on the laptop itself|
|The laptop camera does not start|Allow it in the browser, or type the code|
|This address is not allowed|Add the host name to `allowed_hosts`|
|This database belongs to another mode|Put `mode` back, or run `migrate` for the new mode|
|The laptop clock moved backwards|Correct the Windows clock|
|This folder path is too long|Move the project to a short path|

Details are in `data\<mode>\logs`. Give the request number from the error, not a screenshot of private pages.

## 5. Backup, update and going back

|Command|What it does|
|---|---|
|`python -m parking backup`|Full copy while the program runs. Keeps the last 3|
|`python -m parking restore FOLDER`|Copies a backup into a **new, empty** `data_dir`. Never overwrites|
|`python -m parking export FOLDER`|Results as CSV, without private fields|
|`python -m parking clean`|Deletes old data now. The worker does this every hour|

**To update:** stop the old version. Unpack the new one in another folder and run this there. It makes a backup, installs, and copies settings, bookings and results.

```powershell
powershell -ExecutionPolicy Bypass -File scripts\upgrade.ps1 -Old C:\b7\b7-parking-4598980ab166
```

**By hand:** make a backup, copy `config.toml` to the new folder, then `restore` and `migrate`. **To go back,** stop the new version and start the old folder again. Its data was not touched, but later changes are not in it.

Changes after the last backup are lost if the laptop fails. Copy one backup to another device before the viva.

**To make a new package:** give a short output folder, because Windows has trouble with long paths. `--wheels` adds the Python packages and needs the internet once.

```powershell
.venv\Scripts\python.exe scripts\package.py C:\b7out --wheels
```

**Commands to go back from BaySense 3.2 to version 3.1:** press Ctrl+C in the window of BaySense. Then:

```powershell
Set-Location C:\b7\baysense-1544b810921c
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

## 6. Data

|Table|Holds|
|---|---|
|facility, bay, layout, bay_shape, node, lane|The car park, its outlines and routes|
|media|Photo or clip: real time, source, fingerprint, deleted or not|
|batch|One check: photo, start and end, published or failed, reason|
|observation|One bay in one check: vacant, occupied or uncertain, with a score|
|bay_state|Closed bays, and bays that need a newer photo|
|allocation|Hold or stay: bay, planned time, status|
|advance_request|Plan to visit: 30-minute window, status|
|visitor|Hash of the browser's private value. Removed after 24 hours|
|pass_check|When staff first checked a pass|
|audit|What the operator did|

All times are UTC in milliseconds. Screens show Indian time. Full definitions are in [schema.md](schema.md), and addresses are in [api.md](api.md).

## 7. Limits

- **Dark cars in low sun or deep shadow can look like an empty bay.**
- Information is up to 7 minutes old. Bays can fill in that time.
- The camera sees a car, not whose car. A planned end time does not empty a bay.
- One laptop, one site plan of 10 bays, one fixed view. Distances are schematic.
- Everyone on the hotspot could read the traffic. Do not reuse a passphrase.
- A visitor who deletes cookies can avoid the hold limit.
- Photos are deleted after 7 days in live mode only. After the final assessment, delete your own footage by hand within 30 days.

## 8. Changes

|Date|Change|
|---|---|
|2026-12-26|Design R1 approved. Foundation built|
|2026-12-27|Detection, checks, replay, screens, QR, holds, stays and requests|
|2026-12-27|Results on unseen days. Guidance without a hold now names a zone (D-013)|
|2026-12-27|Retention, backup, restore, export, package and start script|
|2026-12-27|Version 2: new website, choice of bay, pass, route page, phone link, vision page (D-015 to D-018)|
|2026-12-27|Version 3: new design, search strip, public scanner, nearest bay, check-in by staff, Technology page (D-019)|
|2026-12-27|Version 3.1: the name BaySense. The car park is now B7 Car Park, code `b7-lot` (D-020)|
|2026-12-28|Version 3.2: every page is reached from the homepage. Operator link only on the laptop (D-021)|
