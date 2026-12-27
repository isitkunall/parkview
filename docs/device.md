# ESP32-CAM interface

Task 011 • snapshot `S-011` • approved in R1, 2026-12-26 • **hardware not confirmed and not tested (D-003)**

## 1. Role

The ESP32-CAM is a small, low-cost periodic camera. It takes **one still every 5 minutes** and sends it to the laptop, which does the analysis. This shows that a cheap device can feed the system without continuous video. It does not detect cars.

## 2. Board assumptions

|Point|Value|Evidence|
|---|---|---|
|Board|AI-Thinker ESP32-CAM type|Proposed; exact board not confirmed|
|Camera|OV2640, up to 1600 × 1200|[Espressif camera driver](https://github.com/espressif/esp32-camera) lists this sensor and size|
|Extra memory (PSRAM)|Needed above CIF size with JPEG|Same driver page|
|Main camera pins|XCLK 0, SDA 26, SCL 27, power-down 32, VSYNC 25, HREF 23, PCLK 22|[Espressif pin file](https://github.com/espressif/arduino-esp32/blob/master/libraries/ESP32/examples/Camera/CameraWebServer/camera_pins.h), AI-Thinker model|
|Flash LED|GPIO 4|Same file|
|Supply voltage, current, memory-card pins|**Pending**|The maker's page did not show the specifications. Read the datasheet for the actual board before wiring|
|USB programming|**Pending**|Check whether the board needs a separate programmer|

Do not wire anything from this table alone. Pin 0 is used by the camera clock.

**Image size:** 1280 × 720 JPEG if the board gives a stable result, matching the layout. Otherwise make a separate layout version for the size it can produce.

## 3. Sending one image

`POST /api/device/stills`, body is the JPEG, at most 2 MB.

|Header|Meaning|
|---|---|
|`X-Device-Id`|Registered name, such as `cam-01`|
|`X-Seq`|Number that always increases, kept across restarts|
|`X-Captured-At`|UTC capture time|
|`X-Signature`|HMAC-SHA256 of device ID, sequence, capture time and image hash, using a key only this device and the laptop know|

The key itself is never sent. It is stored in a local file that is not shared or committed. This proves who sent the image and that it was not altered. **It does not hide the image on the Wi-Fi network**, so use a private hotspot.

|Result|Meaning|Device action|
|---|---|---|
|202|Accepted|Wait for the next interval|
|200|Same image already received|Treat as success|
|401|Bad signature or unknown device|Stop and show an error|
|409|Sequence reused with different content|Stop and show an error|
|413, 415|Too large, or not JPEG|Report; do not repeat|
|422|Time in the future by over 5 s, or older than 10 min|Correct the clock|
|503 or no answer|Laptop unavailable|Retry after 10, 30 and 60 s, then drop it|

The device keeps only the newest unsent image. An image accepted late is still judged by its capture time, so it may already be out of date.

**Clock:** the device asks `GET /api/device/time` at start and hourly. With no valid time it does not send. The laptop also records the arrival time.

**Offline:** the operator page shows "Camera offline" after two missed intervals. Availability expires by its normal rule. Nothing pretends to be live.

## 4. Examples

- **Valid:** captured 10:05:00, arrives 10:05:03, signature correct: 202, analysed in the next run.
- **Delayed:** captured 10:05:00, arrives 10:09:00. Accepted, but its limit is still 10:12:00.
- **Offline:** nothing after 10:05. At 10:12:00 the sign says "Availability unknown".

## 5. Three kinds of evidence, kept apart

|Test|Proves|Does not prove|
|---|---|---|
|Stored image replay|Software and screens work|Camera or Wi-Fi works|
|Protocol test client on the laptop|The upload rules work|The board works|
|**Bench test with the real board**|Capture and transfer work on that board|Detection accuracy|

## 6. Bench test (task 042)

1. Record the exact board marking, camera, supply and programmer. Photograph the wiring.
2. Take two scheduled stills five minutes apart. Match file hashes on the laptop.
3. Check that each image makes a saved batch.
4. Turn Wi-Fi off for one interval. Confirm retry, then "Camera offline".
5. Turn it on. Confirm the next capture arrives without a restart.
6. Run for one hour if possible and count sent, received and lost images.

**No board:** task 042 stays **OPEN-HW** and the demo uses stored images. **No camera on demo day:** show the recorded bench test, labelled with its date.

## 7. Parts

|Item|Needed|Cost|
|---|---|---|
|Laptop, phone, monitor or projector|Assumed available; confirm|0|
|ESP32-CAM with OV2640|1|**Quote needed**|
|USB programmer, if the board needs it|1|**Quote needed**|
|Suitable regulated supply and cable|1|**Quote needed**|
|Stand or clamp|1|**Quote needed**|
|Printed QR and floor markings, or toy cars|1 set|**Quote needed**|

No price is given because the Indian sellers checked on 2026-12-26 either refused access or did not list the board. The PM records two dated INR quotes before buying.
