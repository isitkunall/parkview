# ESP32-CAM bench test

Task 042 • **OPEN-HW. No board has been supplied, so nothing here has been tested on hardware.**

## What exists

|Part|Status|
|---|---|
|Laptop side: signed upload, repeat and time checks|Works, tested with a stand-in client|
|`firmware/parking_cam`|Written. **Not compiled and not run**|
|Real photo from a real board|None|

The stand-in client is `python -m parking send-test-still`. It proves only that the upload rules work. **Never show it as proof of the camera.**

## Before you start

1. Write down the marking on the board. The pins in the sketch are for the **AI Thinker ESP32-CAM** only.
2. Check its power needs from the seller's document. We could not confirm the supply values.
3. Use a private 2.4 GHz hotspot. The photo is not hidden on the network.

## Set up

1. In `config.toml` set `mode = "live"`, set `host` to the laptop's Wi-Fi address, add that address to `allowed_hosts`, and add a long random key under `[devices]`.
2. Run `migrate`, then `import-layout`, then `add-device cam-01 demo-lot`.
3. Copy `secrets.example.h` to `secrets.h` and fill it in. Use the same key.
4. Open `parking_cam.ino` in the Arduino IDE with the ESP32 board package. Choose **AI Thinker ESP32-CAM** and upload.
5. Start `serve` and `worker` on the laptop. Watch the serial monitor at 115200.

**Your own camera needs its own layout.** The current outlines and detection settings belong to the PKLot view. With another view, every batch will correctly fail as "view not recognised" until 029 and 034 are repeated for that view.

## Record these results

|Step|Expected|Actual|
|---|---|---|
|Board marking, camera, supply, programmer; photo of the wiring|Recorded|Not done|
|Two photos, 5 minutes apart|202 for both; same SHA-256 on both sides|Not done|
|Each photo makes a saved batch|2 batches|Not done|
|Wi-Fi off for one interval|3 retries; then "Camera offline" after 2 missed intervals|Not done|
|Wi-Fi on|Next photo arrives without a restart|Not done|
|One hour|Sent, received and lost counted|Not done|

## If there is no board

The demo uses stored photos, and we say so. Task 042 stays OPEN-HW, and we make no claim about the camera hardware.
