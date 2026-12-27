# Architecture

Task 007 • snapshot `S-007` • approved in R1, 2026-12-26

## 1. Choice

|Point|Option A: Flask + server-rendered pages|Option B: FastAPI + separate JavaScript front end|
|---|---|---|
|Fit|Mostly forms and simple pages|Better for many API clients|
|Moving parts|One language, few packages|Two build systems|
|Our work is|Blocking: SQLite and OpenCV|Async gives little benefit here|
|If JavaScript fails|Forms and text still work|Page may be blank|
|Team effort|Lower|Higher|

**Choose A.** Main reason: fewer parts for four students, and pages that still work when scripts fail. This is decision D-007.

|Part|Version checked on 2026-12-26|Role|
|---|---|---|
|Python|3.12 (3.12.10 is on the checked laptop)|Everything on the laptop|
|Flask|3.1.3|Pages and API|
|waitress|3.0.2|Windows-friendly web server|
|opencv-python-headless|5.1.0.95|Image work|
|NumPy|2.5.5 (needs Python 3.12 or later)|Arrays|
|SQLite|3.49.1, included with that Python|Storage|
|segno|1.6.6|QR image|
|tzdata|2026.6|Indian time on Windows|
|pytest, ruff, Playwright|9.2.0, 0.17.8, 1.66.1|Tests only|

Versions and Python limits come from each package's [PyPI](https://pypi.org/) record. OpenCV declares NumPy 2 or later, so the pair is compatible **on paper**. Task 021 must install and import them together, then lock exact versions. OpenCV 5 is a new major version. If the fallback detector fails on it, use the newest 4.x release and record why.

**Not added:** login library, message queue, cloud service, front-end framework, GPU library.

## 2. Data flow

```mermaid
flowchart LR
  CAM[ESP32-CAM still] -->|signed upload| WEB
  FILE[Stored photo or clip] -->|operator import| WEB
  WEB[Web process] <--> DB[(SQLite)]
  WEB --> MEDIA[/Private media folder/]
  WORKER[Worker process: one scheduler + detection] <--> DB
  MEDIA --> WORKER
  WEB --> SIGN[Entrance sign browser]
  WEB --> PHONE[Visitor phone browser]
  WEB --> OP[Operator browser]
```

## 3. Processes on the laptop

```mermaid
flowchart TB
  subgraph Laptop
    W[waitress + Flask, 8 threads]
    K[worker, single instance]
    D[(one database per mode)]
    M[/media, not web-served/]
  end
  Projector -->|loopback browser| W
  Phone -->|private Wi-Fi| W
  ESP32 -->|private Wi-Fi| W
  W --- D
  K --- D
  K --- M
```

- **Web process** answers pages and visitor actions. It never runs detection.
- **Worker process** runs the scheduler and detection. A database lease lets only one worker act; a second one exits with a clear message.
- **Modes:** `live`, `replay` and `test` each use their **own database and media folder**. One server runs one mode, so replay cannot touch physical records. The page always shows the mode.

## 4. Snapshot to guidance

```mermaid
sequenceDiagram
  participant S as Camera or replay
  participant W as Web
  participant K as Worker
  participant D as SQLite
  participant P as Sign or phone
  S->>W: still + capture time
  W->>D: record media
  K->>D: claim due batch
  K->>K: check view, classify 10 bays
  K->>D: publish all results in one transaction
  P->>W: scheduled reload or refresh
  W->>D: latest batch + holds, one rule
  W-->>P: count, route, seconds left
  Note over P: hides advice when seconds run out
```

## 5. Refresh without push

- The sign reloads every 30 seconds. Phones refresh when the visitor taps or an action completes.
- Each answer includes **seconds of validity left**. The page counts down on its own timer and hides advice at zero, even without a network. It does not trust the phone's clock.
- A page restored from sleep hides its advice until it has reloaded.

## 6. Network

- Preferred: the team's own Wi-Fi hotspot with laptop, phone and ESP32 on 2.4 GHz.
- `localhost` in a QR points to the phone itself, so the QR uses the configured `PUBLIC_BASE_URL`, such as `http://192.168.x.x:8000`. The server refuses to generate a QR for a loopback address and answers only listed host names.
- Some campus networks block phones from reaching laptops. Test before the viva.
- **Planning from home** needs a reachable address. In our demo the facility link works only on the same network, and we say so. Public hosting would need HTTPS, stronger operator login, abuse limits, monitoring, backups and permission. It is out of scope.

## 7. Limits

|Resource|Plan|
|---|---|
|Checked laptop|Intel i5-1155G7, 4 cores, 7.7 GB usable memory|
|Memory budget|1 GB for our two processes, leaving room for browser and Windows|
|Database writers|SQLite allows one at a time; transactions stay short and wait up to 2 seconds|
|Design size|2 facilities, 20 bays, 20 phones|
|Beyond that|Move to a server database and separate workers. Not claimed or tested|

Fonts, icons, QR and scripts are stored locally. No page needs the internet.
