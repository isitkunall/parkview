# Recording guide

Task 028 • supports [vision.md](vision.md), sections 5 and 6 • **no footage has been supplied yet**

## Before filming

1. Get written permission from the owner or college. Note who gave it, when, and what it allows.
2. Pick one fixed, high place that sees all bays. The front row must not hide the back row.
3. Fix the phone in place. Use landscape, 1280 × 720. Lock focus and exposure if the phone allows it.
4. Choose an angle that avoids faces and number plates.
5. Check that the phone clock is right.

## What to record

|Need|Amount|
|---|---|
|Sessions|6 at different times: 3 calibration, 3 unseen|
|Length|30 to 60 minutes each|
|Photos|One every 5 minutes, or one long clip|
|Scenes|Empty, partly full and full; sun, shade and dim light if possible|
|Real state|Someone on site writes down each bay **every minute**|

One empty photo is needed as the reference. It must come from a calibration session or setup.

**Tabletop model:** toy cars on a drawn layout, filmed the same way. This needs no site permission and is useful for testing the process and the demo. Its results must never be called real car park accuracy.

## Folder

Put masked copies in `media/`. Git ignores this folder. Keep the originals somewhere private and separate.

**manifest.csv**, one row for each file:

`file,sha256,kind,session,set,captured_at,source,permission,masked`

- `kind`: photo or clip
- `set`: calibration or unseen. One session is never in both.
- `captured_at`: such as `2026-12-26T10:00:00+05:30`
- `permission`: who allowed it and when
- `masked`: yes or not needed

Get `sha256` in PowerShell with `Get-FileHash media\name.jpg`.

**labels.csv**, one row for each bay in each file:

`file,bay,state,labelled_by`

- `state`: vacant, occupied or unclear
- For a clip, label the state at its **last frame**.
- Label by looking at the picture or the on-site notes. Never copy the program's answer.

## Check it

```powershell
.venv\Scripts\python.exe -m parking check-media media --bays A01 A02 A03 A04 A05 B01 B02 B03 B04 B05
```

This finds changed, unreadable, duplicate and unlisted files, wrong sizes, missing labels or permission, and sessions used on both sides. A person must still check the camera angle, the masking, and that the permission is real.
