# Screens and journeys

> **D-019 replaced the look and added screens (version 3).** The journeys, states and wording below still hold.

Every page below is reached by links from the homepage (D-021). The operator login is linked only on the laptop that runs the website.

|Page|Address|What is on it|
|---|---|---|
|Home|`/`|Garage photo, phone, ticket and sign; search strip; spaces now; three steps|
|Find Parking|`/find`|Search strip, car parks, area map|
|Choose a bay|`/f/b7-lot`|Map with cars, lanes, entrance and exit, legend, nearest bay, stay and summary|
|Plan a visit|`/f/b7-lot/request`|Time window and stay. Not a reservation|
|My Booking|`/me`|Pass with QR, time left, change, end|
|Navigate|`/me/route`|Drawn route, steps, next direction, help if the bay is taken|
|How It Works|`/how-it-works`|Four steps. The phone changes while you scroll|
|Technology|`/technology`|One checked photo, test results, trips saved, what we do not claim|
|Scan QR|`/scan`|Camera, light, picture, typed code|
|Entrance sign|`/f/b7-lot/sign`|Count, zones, arrows, map, QR, image time. Main website button, hidden in full screen|
|Scan a pass|`/operator/check`|Camera, picture or code, then **Confirm check-in**|

![Homepage](images/home.png)

Task 017 • snapshot `S-017` • approved in R1, 2026-12-26 • calls are in [api.md](api.md)

## 1. Entrance sign

```
+--------------------------------------------------------------+
| B7 Car Park (schematic)         Replay - simulated 10:02 |
|                                                              |
|      2  spaces available             +-----------+           |
|                                      |    QR     |           |
|   <  Zone A   1        Zone B   1  > |           |           |
|                                      +-----------+           |
|                                      Scan only when          |
|   Image taken 10:00 - 2 min ago      safely stopped          |
|   Spaces can change after the image. 192.168.1.20:8000/f/... |
+--------------------------------------------------------------+
```

The largest item is the count, then zones and arrows. The page reloads every 30 seconds.

## 2. Phone page (from QR)

```
+------------------------------+
| B7 Car Park             |
| 2 spaces available           |
| Image taken 10:00, 2 min ago |
|                              |
| Zone A has spaces            |
| 1 Turn left at the junction  |
| 2 Take the first empty bay   |
| [ map, path to the zone ]    |
|                              |
| How long will you stay?      |
| [  60  ] minutes (15-240)    |
| [ Hold a space for 5 min ]   |
| Another car can still park   |
| there.                       |
| Refresh   |  Plan a visit    |
+------------------------------+
```

## 3. After holding

```
| A03 is held for you          |
| until 10:07 (4 min 40 s)     |
| 1 Turn left at the junction  |
| 2 A03 is third on your right |
| [ I have parked in A03 ]     |
| This bay is taken  | Cancel  |
```

**Safety:** "I have parked" is used only after stopping. The page says "Follow the signs first. Ask a passenger to read, or stop safely."

## 4. Active stay

```
| Parked in A03                |
| Your planned end: 10:36      |
| Camera: not yet seen         |
| Add [ 15 ] min   [ Extend ]  |
| [ Leave now ]                |
```

At 10:26 the badge becomes "Ending soon". At 10:36 it becomes "Overdue – extend or release". The planned end is labelled **your estimate**; the camera line is labelled **last image**.

After release: "Thank you. A03 will be offered again after a new image shows it empty."

## 5. Plan a visit

```
| Request parking              |
| Car park  [ B7 Car Park  v ] |
| Arrive    [ date ] [ time ]  |
| You can arrive within 30 min |
| Stay      [ 60 ] minutes     |
| ! This does not reserve a    |
|   space. We check on arrival.|
| [ Send request ]             |
```

Receipt: **"Request received – not a reservation"**, window, stay, private code with a copy button, "Anyone with this code can manage this request", and Cancel. In the arrival window it shows **"I have arrived – find a space"**.

**Directions to the car park** open the visitor's own map app and are labelled "Directions to the site". They are separate from the route inside. The demo site has no real location, so the link is hidden there.

## 6. Operator

```
| Replay - simulated 10:05     Batch: ready     Camera: offline |
| [ Next snapshot ]  [ Reset replay ]                           |
| Import still or clip: [file] taken at [date][time] [Import]   |
| Batches: 10:05 published 9 of 10 bays decided                 |
|          10:00 published                                      |
|          09:55 failed - camera view moved                     |
| Bays: A01 [Close] A02 [Close] ...                             |
```

Buttons are disabled while a batch runs. Reset asks the operator to type RESET and lists what will be deleted: replay data only.

## 7. States and wording

|State|Sign|Phone|Way forward|
|---|---|---|---|
|Loading|Keeps the last valid view|"Checking…"|Text stays usable|
|No image yet|"Availability unknown. No image yet."|Same|Refresh|
|Available|Count and zones|Bay and route|Hold|
|Full|**"Full"**|"No free bay in the 10:00 image."|Try after the next image|
|None confirmed|**"No spaces confirmed"**|"Some bays could not be checked."|Try later|
|Out of date|**"Availability unknown. Drive with care."**|"Last image was 10:00. Too old to use."|Refresh|
|Batch failed, last one valid|Count plus "Latest update failed"|Same|Uses the last image until its limit|
|Offline|Hides count at its limit; "Connection lost"|Keeps held bay and text; hides availability|Reconnects on reload|
|Uncertain bay|Not counted|"Uncertain" on the map|–|
|Someone took it first|–|"That space was just taken."|New bay or no-space message|
|Hold ended|–|"Your hold ended at 10:07."|Request again|
|Site closed|"Closed"|"Not taking requests now."|Other sites|
|Unknown site|–|"We could not find this car park."|List of sites|
|Server problem|"Availability unknown"|"Something went wrong. Nothing was changed, or try again safely."|Retry with the same key|
|Recovered|Normal view with a new image time|"Updated"|–|

## 8. Journeys

1. **QR:** stop, scan, `/f/b7-lot`, set stay, hold, follow text, park, check in, extend or leave.
2. **No phone:** read "Zone B 1" and its arrow, turn right, take the first empty bay. The camera sees the car in a later image.
3. **Plan ahead:** open the link, send request, keep the code, arrive, "find a space", get a hold or an honest no-space reply.
4. **Bay taken:** "This bay is taken", get B01 with a route from the current position, or leave.
5. **Operator demo:** next snapshot, sign changes at its next reload, failed image, recovery, reset.

## 9. Every control and where it leads

|Control|Leads to|
|---|---|
|Hold a space|Screen 3, or an error beside the button|
|I have parked|Screen 4|
|This bay is taken|Screen 3 with a new bay, or the no-space message|
|Cancel|Phone page|
|Extend|Screen 4 with a new time|
|Leave now|Confirm, then the thank-you message|
|Plan a visit, Send request|Screen 5, then receipt|
|I have arrived|Screen 3, or the no-space message with the request kept|
|I have a code|Receipt|
|Refresh|Same page with fresh data|
|Next snapshot, Reset, Import, Close bay|Operator page with the result|

No other controls are shown.
