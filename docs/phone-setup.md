# Phones, QR code and Wi-Fi

Tasks 048, 079 and 098 • 2026-12-27

## Connect a phone

1. Turn on a phone hotspot. Connect the laptop to it, and the visitor's phone too.
2. In the project folder, run:

   ```powershell
   .venv\Scripts\python.exe -m parking phone
   ```

   It finds the laptop's Wi-Fi address, shows it, and asks before it changes `config.toml`. The old file is kept as a dated copy.
3. Close the program with Ctrl+C and start it again with `scripts\start.ps1`. The line **Phones:** shows the link.
4. Log in as staff on the laptop and open **Phone link**. It shows the QR and says if the link answers.
5. Scan that QR, or the one on the entrance sign.

**The address changes** when you use another Wi-Fi or hotspot. Then repeat steps 2 and 3.

## If the phone cannot open the page

|Check|How|
|---|---|
|Same network|Phone and laptop must use the same hotspot. Turn off mobile data on the phone if it warns "no internet"|
|Windows network type|Settings → Network & internet → Wi-Fi → your network → **Private network**|
|Windows Firewall|If Windows asks about Python, allow **private** networks only|
|College Wi-Fi|It often stops devices from seeing each other. Use a hotspot|
|Two addresses|`python -m parking phone --address 192.168.1.20` chooses one|

## What phones can open

|Address|Phone|Laptop|
|---|---|---|
|Car park, booking, pass, route, website pages|Yes|Yes|
|Staff pages (`/operator`)|**No, always refused**|Yes, at `http://127.0.0.1:8000/operator`|

## Which scanner works where

|Way to scan|Phone on the Wi-Fi link (http)|Laptop (`127.0.0.1`)|
|---|---|---|
|The phone's own camera app, pointed at the entrance sign|**Yes. This is the main way**|–|
|**Scan QR** page: live camera and light|No. Browsers allow a page to use the camera only on https or on the laptop itself. The page says so|Yes. A laptop has no light|
|**Scan QR** page: take or choose a picture|Yes|Yes|
|**Scan QR** page: type `demo-lot`|Yes|Yes|
|**Scan a pass** for staff|No, always refused|Yes: camera, picture or typed code|

The scanner reads pictures on the visitor's own device and does not send them. It accepts only car park codes of this website. A parking pass or another website's code is refused with a reason.

To use the live camera on phones you would need https with a certificate that the phones trust. This project does not set that up.

## Check it with real phones

Write the results in `evidence/074.md`. No automatic test can replace these.

- [ ] Android: camera app reads the sign and opens the car park
- [ ] iPhone: the same
- [ ] Phone: **Scan QR** → take a picture of the sign
- [ ] Phone: hold a bay, open the pass, follow **Navigate**, confirm parking, end
- [ ] Laptop camera reads the pass from the phone's screen, then **Confirm check-in**
- [ ] Sign on the projector: the QR is read from 1.5 m, the count from 5 m

## Limits

- The link works **only on the same Wi-Fi or hotspot**. A visitor at home cannot open it.
- The QR never contains `localhost`. If there is no phone link, the sign says so instead.
- The connection is not encrypted (http). Use a private hotspot, and do not enter private details.
- Staff scan passes on the laptop. Phone browsers do not allow the camera on an http page.

**Not yet tested with a real phone.** The laptop can only prove that its own address answers. The test belongs to task 074.
