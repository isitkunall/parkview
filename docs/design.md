# Design system

> **D-019 replaced the look (version 3).** The rules below on colour with a word and an icon, text size, focus and honest wording still hold. The colours and the typeface are now these:

|Use|Colour|
|---|---|
|Dark pages, main text on light|#191919|
|Light pages, text on dark|#FFF9EA|
|Main button, pass, signs|#F5BB42|
|Bay status|Green, red, orange, blue, grey and purple, **only on the map and its legend**, always with a word or icon|

- Headings: Archivo, wide and bold. Text: Overpass. Both are stored in the project.
- Motion: one opening per page, and answers to what the visitor does. Nothing repeats without end. All of it stops when the device asks for reduced motion.
- The values are in `parking/static/css/tokens.css`, and `tests/test_design.py` checks their contrast.

Task 016 • snapshot `S-016` • approved in R1, 2026-12-26

**Principles:** one main action per screen; status always has colour, **words and an icon**; the age of information is always next to the count; estimates are never styled as camera facts.

## 1. Status styles

Contrast is calculated for text on its background. The target is at least 4.5:1.

|State|Text|Background|Contrast|Icon|Pattern|
|---|---|---|---|---|---|
|Available|#FFFFFF|#0B6B45|6.6|Tick|Solid|
|Occupied, In use|#FFFFFF|#B3261E|6.5|Car|Solid|
|Ending soon|#14262B|#FFB224|8.7|Hourglass|Solid, dark border|
|Held|#FFFFFF|#1D4F91|8.1|Clock|Solid|
|Overdue|#FFFFFF|#6E1010|12.0|Exclamation|Double border|
|Waiting for new image|#14262B|#C9D8E2|10.7|Camera|Dotted border|
|Uncertain|#FFFFFF|#5E4B8B|7.4|Question mark|Diagonal lines at edge|
|Out of date, No data|#14262B|#E3E6E7|12.5|Crossed clock, dash|Dashed border|
|Closed|#FFFFFF|#55606A|6.4|Bar|Solid|

Orange on white has a contrast of only 1.8, so it always has a dark border. Each state differs by word and icon, so it still works in greyscale or for colour-blind users.

## 2. Other colours

|Use|Colour|Contrast|
|---|---|---|
|Main text on white, on page grey #F3F6F5|#14262B|15.6, 14.4|
|Secondary text|#4A5B60|7.1, 6.5|
|Main button|#FFFFFF on #0B5C6B|7.6|
|Focus outline, 3 px with 2 px gap|#0B5C6B|7.6|
|Input border|#6B7B80|4.4 (3:1 needed)|
|Dark sign text|#F3F6F5 on #0F1E22|15.7|
|Dark sign available count, warning|#5FD6A0, #FFC554 on #0F1E22|9.4, 10.9|

Phones use the light theme. The sign uses light by default; the dark theme (FR-31) is for a dim room. In bright light, choose the light theme and check it on site.

## 3. Type and spacing

- System font, no download. Numbers use equal widths.
- Phone: body 16 px, small 14 px minimum, headings 20 and 24 px, bay name 40 px. Line height 1.5.
- Text can grow to 200% without lost content.
- Spacing: 4, 8, 12, 16, 24, 32, 48 px. Corner radius 8 px.
- Touch targets: at least 44 × 44 px, 8 px apart.

## 4. Entrance sign

|Item|Printed or projected height|Readable target|
|---|---|---|
|Count|At least 25 cm|Clear at 5 m|
|Zone and arrow|At least 12 cm|Clear at 5 m|
|Image time and warnings|At least 5 cm|Clear at 5 m|
|QR|At least 15 cm wide, white margin of 4 modules|Scans from 1.5 m|

These are for a projector. On a laptop monitor, scale down and state the shorter tested distance.

**Test:** five people stand at 5 m and read the count, zone and age within 3 seconds. Target: all five correct. Scan the QR with two phones, three times each, from 1.5 m.

The sign must say: **"Scan only when safely stopped."** Place the QR where a stopped car does not block the entrance.

## 5. Page widths

|Width|Layout|
|---|---|
|320–599 px|One column; text route above the map|
|600–1023 px|One wider column|
|1024 px and more|Operator: two columns|
|1366 × 768, 1920 × 1080|Sign, no scrolling|

## 6. Components

|Component|Behaviour|
|---|---|
|Status badge|Icon and word; full label for screen readers|
|Age line|"Image taken 10:00, 2 min ago". Becomes "Out of date" at the limit|
|Main button|Shows "Working…" and cannot be pressed twice; the server also prevents duplicates|
|Form error|Message beside the field and summary at the top, which receives focus|
|Confirm box|Focus moves in, stays in, and returns on close. Escape cancels|
|Live messages|Polite for updates, immediate only for errors|
|Map|Drawing with bay names; the same information is in a list|
|Connection bar|"Offline. Showing your saved bay."|
|Mode bar|"Replay – simulated time 10:05" on every page in replay mode|

Movement is limited to short fades and stops when the device asks for reduced motion. The sign never flashes.
