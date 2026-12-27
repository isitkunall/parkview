# Computer Vision Empty Parking Lot Slot Detection and Emissions Minimizer

Group B7, BMSIT&M. A student prototype that runs on one Windows laptop. It checks a photo of a small car park every 5 minutes, shows free spaces on an entrance screen, and guides visitors by phone.

![Entrance sign showing 9 spaces, zone arrows and a QR code](docs/images/sign.png)

## What it does, and what it does not

|Question|Answer|
|---|---|
|Does detection work?|All targets were met over three unseen days together, but **the sunny day failed**. [Results](docs/evaluation.md)|
|Does guidance shorten the trip?|**The median saving is zero.** A few trips avoid a full loop. [Results](docs/environment.md)|
|Does it save CO₂?|**We make no claim.** No real distance was measured|
|Does it guarantee a space?|No. Any car can park in a held bay|
|Does it use a Raspberry Pi?|No. The laptop does all image checks|
|Is the ESP32-CAM tested?|**No.** The code is written, but we have no board. [Bench test](docs/bench.md)|
|Can it go on the internet?|No. Use it only on a private hotspot|

## Set up (once)

You need Windows and Python 3.12. Use a short folder such as `C:\b7`, because Windows has trouble with long paths. Open PowerShell in the project folder.

1. Install the packages. The release zip contains them, so no internet is needed.

   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
   ```

2. Create your private settings. You choose an operator passphrase.

   ```powershell
   .venv\Scripts\python.exe -m parking init-config
   ```

3. Create the database.

   ```powershell
   .venv\Scripts\python.exe -m parking migrate
   ```

4. Add the demo car park.

   ```powershell
   .venv\Scripts\python.exe -m parking import-layout layouts\demo-lot.json demo-lot media\calibration\2013-03-09_07_30_01.jpg --vision layouts\demo-lot.vision.json
   ```

5. Load the replay, which shows real PKLot photos at simulated times.

   ```powershell
   .venv\Scripts\python.exe -m parking load-replay media layouts\demo-lot.replay.json
   ```

## Start and stop

```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```

This starts the image checker and the web pages together. Press Ctrl+C to stop both. Saved data stays.

|Page|Address|
|---|---|
|Operator|<http://127.0.0.1:8000/operator>|
|Entrance sign|<http://127.0.0.1:8000/f/demo-lot/sign>|
|Phone page|<http://127.0.0.1:8000/f/demo-lot>|

## Guides

- [Manual](docs/manual.md): operator, visitor, problems, backup, data and limits
- [Five-minute demo and viva questions](docs/demo.md)
- [Phones, QR code and Wi-Fi](docs/phone-setup.md)
- [All documents](docs/INDEX.md) and [progress](control/PROGRESS.csv)

## Test

```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1 -Dev
```

```powershell
powershell -ExecutionPolicy Bypass -File scripts\check.ps1
```

The first command needs the internet. Tests use temporary folders and never open your `data` folder. The browser tests use Microsoft Edge.

## Photos

PKLot, by Almeida, Oliveira, Britto, Silva and Koerich (2015), CC BY 4.0. To rebuild the full photo folder from the downloaded archive:

```powershell
.venv\Scripts\python.exe -m parking import-pklot C:\path\PKLot.tar.gz C:\path\work media
```

## Keep private

Never share `config.toml`, the `data` folder or your own footage. Git ignores them, and `scripts\package.py` leaves them out.
