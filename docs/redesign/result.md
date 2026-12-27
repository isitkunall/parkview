# Redesign result: before and after

> This page describes version 2.0. Version 3.0 replaced the look: see D-019 in [decisions.md](../decisions.md) and [v3.md](v3.md).

Task 095 • 2026-12-27 • version 2.0 • tests and limits are in [evidence/094.md](../../evidence/094.md)

## 1. Before and after

Status: **Checked** means seen in Edge on this laptop and covered by an automatic test. **Needs a phone** means the laptop cannot prove it.

|Before|Problem|Now|Checked by|Status|
|---|---|---|---|---|
|List of car parks as first page|No homepage, looked like plain HTML|Homepage: one real camera photo turns into the map, then a car drives to an empty bay|`test_website`|Checked|
|Narrow page, tiny map|Could not see the car park|Map fills the page. Zoom, drag, keyboard, tap a bay|`test_scene`, `test_journey`|Checked|
|Server always chose the bay|No choice|Tap a bay on the map, or let the site choose. A taken bay is refused, never swapped|`test_bookings`, `test_journey`|Checked|
|One minutes field|Basic booking|30 min, 1, 2, 4 hours or own time, then a review, then hold|`test_journey`|Checked|
|No QR unless a file was edited by hand|QR missing on the sign|`python -m parking phone` sets it. Sign and staff page explain any problem|`test_network`, QR decoded from the picture|Checked; **scan needs a phone**|
|No booking pass|Nothing to show to staff|Pass with QR and code. Others see no details|`test_passes`|Checked|
|–|Staff could not verify a booking|Pass check by laptop camera, picture or typed code|`test_check`, with a simulated camera|Checked; **real webcam not tried**|
|Written directions only|Hard to follow|Drawn route from entrance to bay, two or three written steps|`test_scene`, `test_journey`|Checked|
|Small sign|"Full" and count not easy to see|Very large count, arrows, map and QR. Fits 1280×720, 1366×768 and 1920×1080|`test_screens`|Checked; **projector not tried**|
|Staff page with one long list|Detection not visible|Overview, Vision (photo, outlines, scores, photo before), Bookings, Pass check, Phone link|`test_operator_pages`|Checked|
|Staff login open on the Wi-Fi|Anyone on the hotspot could try|Staff pages refuse every address except the laptop|`test_network`|Checked|
|Results only in documents|Visitors could not see the limits|Impact page with measured, simulated and estimated results, and no CO₂ claim|`test_website`|Checked|
|No place search|–|Search by Bengaluru area. Three real malls are marked "Not connected"|`test_website`|Checked|
|Update by hand|Old backups could not be opened by a newer version|`scripts\upgrade.ps1`, tried on a copy of the installed version|`test_keep`, evidence/095|Checked|

## 2. The journeys you asked to test

|#|Journey|Result|Where|
|---|---|---|---|
|1|Open the homepage|Pass|`test_website`, pictures at 5 sizes|
|2|Find a car park|Pass|`test_find_by_area`|
|3|See availability|Pass|`test_pages`|
|4|QR at the entrance|Pass: decoded by the program|`test_qr_opens_the_same_site_as_the_sign`|
|5|Open on a phone|**Needs a phone.** Passed at phone size in Edge|074|
|6|Choose a space|Pass|`test_book_from_map`|
|7|Reserve it|Pass|scripted demo, twice|
|8|Several people at once|Pass: 20 visitors, one bay, one winner|`test_twenty_visitors_one_chosen_bay`|
|9|No double booking|Pass|same test, and the database rule|
|10|Get a pass|Pass|`test_owner_sees_the_pass`|
|11|Check the pass QR|Pass with a simulated camera|`test_scan_with_simulated_camera`|
|12|Navigate|Pass. It does not follow the car|`test_route_page_shows_the_way_to_the_held_bay`|
|13|Confirm arrival|Pass|scripted demo|
|14|Extend|Pass|scripted demo|
|15|Cancel, and leave|Pass|scripted demo|
|16|Bay taken by someone else|Pass: a new bay and a new route|`test_taken_bay_gives_new_route_from_here`|
|17|New photo changes the count|Pass|`test_new_image_comes_in_by_itself`, scripted demo|
|18|Old or missing data|Pass: no bay can be chosen|`test_old_image_disables_choice`|
|19|Reset the demo|Pass|scripted demo|
|20|Restart, data stays|Pass|`test_real_server_starts_stops_and_keeps_data`|

## 3. Your ten questions

|#|Question|Answer|Why|
|---|---|---|---|
|1|Does a first-time visitor understand how to book?|**Probably.** Not proven|One clear button on every page, and four steps on the homepage. Nobody outside has tried it yet|
|2|Does it look professional in a presentation?|**Yes, in my view**|Own colours, typeface, map and logo. Two review rounds. The team should judge it too|
|3|Is it memorable?|**Yes, in my view**|The photo that turns into the map is real data, not decoration|
|4|Is the map useful and interactive?|**Yes**|You book on it, with mouse, touch or keyboard|
|5|Can a visitor scan and finish on a phone?|**Not proven**|Every step works at phone size. Windows Firewall and the Wi-Fi must be tried with a real phone|
|6|Can a visitor find the bay?|**Yes, as a drawing**|Route and steps agree with the layout in every test. No position tracking|
|7|Does it show real computer vision?|**Yes**|Vision page: photo, outlines and score for each bay. The sunny day is still weak: 78.5%|
|8|Does every action work?|**Yes, in tests**|Every link on public and staff pages is opened by a test, and the demo uses the main buttons|
|9|Is it as good as your references?|**Close, but smaller**|They show large real buildings and photos. We have one car park of ten bays|
|10|Does it work offline in class?|**Yes on this laptop**|Installed without internet, demo played twice. Try it once on the presentation laptop|

## 4. What is still weak

- Ten bays and one camera view. A larger map would be invented.
- Everyone on the hotspot could read the traffic, because it is plain http.
- A car without the app can take a held bay. There is no gate.
- A phone page notices a new photo within 30 seconds, not at once.
- The name "BaySense" had only a web search, not a trademark check.
- No person outside the project, no screen reader, no iPhone and no Android phone has been tried.
