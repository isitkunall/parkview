# Service contracts

Task 015 • snapshot `S-015` • approved in R1, 2026-12-26

**Common rules**
- JSON in UTF-8. Times are ISO 8601 UTC, for example `2026-12-26T04:30:00Z`.
- Visitor and operator changes need the cookie and an `X-CSRF-Token`. Pages also work as normal forms.
- Hold, request, redeem, check-in, extend, release, cancel and taken-bay calls need an `Idempotency-Key` of 16–64 characters.
- `Cache-Control: no-store` on everything except versioned static files.
- Unknown fields and values out of range are refused.
- Every reply has `X-Request-Id`.

## 1. Pages

|Page|Shows|
|---|---|
|`GET /`, `/find`, `/how-it-works`, `/technology`, `/help`, `/about`|Website. `/impact` leads to `/technology`|
|`GET /start?site=&date=&time=&stay=`|Sends the search strip to the map, or to the advance request for a later time. 400 outside the next 24 hours|
|`GET /scan?code=`|Scanner for entrance codes. With a valid `code` it opens the car park|
|`GET /f/{facility}`|Phone page|
|`GET /f/{facility}/sign`|Entrance sign with QR|
|`GET /f/{facility}/qr.png`, `qr.svg`|Phone link as QR. 404 without a phone link|
|`GET /f/{facility}/request`|Advance request form|
|`GET /me`, `/me/route`|My hold, stay or requests, and the drawn route|
|`GET /pass/{code}`|The owner sees the booking. Anyone else sees only "This is a parking pass"|
|`GET /operator`, `/operator/login`, `/operator/vision`, `/operator/bookings`, `/operator/check`, `/operator/phone`|Operator pages. **403 on the Wi-Fi address** (D-018)|

## 2. Public reads

|Call|Returns|
|---|---|
|`GET /healthz`|200 if the process runs|
|`GET /readyz`|200, or 503 if database or migrations are not ready. Lists only named checks|
|`GET /api/facilities`|ID, name, open|
|`GET /api/scan?code=`|Car park behind an entrance code. 422 `not_ours` or `is_pass`, 404 for an unknown car park (D-019)|
|`GET /api/f/{facility}/availability`|See below|
|`GET /api/f/{facility}/route`|Route to the recommended bay, or `null` with a reason|

```json
{
  "facility": "demo-lot",
  "mode": "replay",
  "site_status": "available",
  "count": 2,
  "zones": [{"id": "A", "count": 1}, {"id": "B", "count": 1}],
  "observed_at": "2026-12-26T04:30:00Z",
  "server_time": "2026-12-26T04:32:00Z",
  "valid_until": "2026-12-26T04:37:00Z",
  "valid_for_seconds": 300,
  "last_attempt": "ok",
  "version": 41,
  "bays": [{"id": "A03", "zone": "A", "status": "available", "note": null}]
}
```

`site_status` is `available`, `full`, `none_confirmed`, `unknown` or `closed`. When it is `unknown`, `count` is `null`, never 0. `status` uses the labels in [states.md](states.md). Scores, file names and media IDs are never public. The bays list is shortened in this example.

## 3. Visitor actions

|Call|Body|Success|Saved effect|
|---|---|---|---|
|`POST /api/f/{facility}/holds`|`stay_minutes` 15–240, `seen_version`, optional `bay` (D-016)|201 with bay, expiry, route|Allocation held|
|`GET /api/me`|–|Own bookings only|None|
|`POST /api/allocations/{id}/check-in`|`expected_version`|200 with departure|Active|
|`POST /api/allocations/{id}/extend`|`add_minutes` 5–120, `expected_version`|200 with new departure|Departure moved|
|`POST /api/allocations/{id}/release`|–|200|Released, recheck set|
|`POST /api/allocations/{id}/cancel`|–|200|Cancelled, recheck set|
|`POST /api/allocations/{id}/taken`|–|200 with new bay, or with `bay: null`|Moved or ended, recheck set|
|`POST /api/f/{facility}/requests`|`window_start`, `stay_minutes`|201 with code and "not reserved" text|Request pending|
|`POST /api/requests/recover`|`code`|200, linked to this browser|Owner link changed|
|`POST /api/requests/{id}/cancel`|–|200|Cancelled|
|`POST /api/requests/{id}/redeem`|–|201 with hold|Request used, allocation held|

`seen_version` only helps the reply say "availability changed". It never decides the result.

**Example.** The visitor saw A03, but it was taken a moment earlier:

```json
{"allocation": "k7Qm2", "bay": "B02", "status": "held",
 "hold_expires": "2026-12-26T04:47:00Z", "changed_since_seen": true,
 "message": "Availability changed. B02 is held for you in this app until 10:17. Another car can still park there."}
```

## 4. Operator actions

|Call|Purpose|
|---|---|
|`POST /api/operator/login`, `/logout`|Start and end a session|
|`POST /api/operator/f/{facility}/media`|Import a still (max 10 MB) or clip (max 200 MB) with capture time|
|`GET /api/operator/f/{facility}/media`, `/batches`|History and failure reasons|
|`GET /api/operator/media/{id}/preview`|Reduced image, operator only|
|`DELETE /api/operator/media/{id}`|Delete the file, keep results|
|`POST /api/operator/f/{facility}/batches`|Ask the worker to analyse one item; returns 202|
|`POST /api/operator/replay/next`|Next snapshot, replay mode only|
|`POST /api/operator/replay/reset`|Needs `confirm: "RESET"`, replay mode only|
|`POST /api/operator/f/{facility}/bays/{id}/block`, `/unblock`|Close or reopen a bay|
|`POST /api/operator/allocations/{id}/end`|End a stay for support, with a reason|
|`POST /api/operator/check`|Check a pass: `code`, or a `picture` that is read and not kept (D-017)|
|`POST /api/operator/check-in`|Start the stay of a held bay: `code`. Works once, and is audited (D-019)|

In live mode the replay calls return 409 `wrong_mode`. While a batch runs, a second request returns 409 `batch_running`.

## 5. Device

`POST /api/device/stills` and `GET /api/device/time`, as described in [device.md](device.md).

## 6. Errors

```json
{"error": {"code": "no_space", "message": "No space is confirmed right now.", "retry_after_seconds": 180, "request_id": "r-8f2c"}}
```

|HTTP|Code|When|
|---|---|---|
|400|`invalid_input`|Missing, wrong or out-of-range value; names the field|
|401|`login_required`, `bad_signature`|Operator or device not verified|
|403|`bad_token`|Form token missing or wrong|
|404|`not_found`|Unknown facility or item, **or someone else's booking**|
|409|`no_space`|Nothing offerable at commit|
|409|`bay_taken`|The named bay cannot be held. Nothing is held|
|409|`already_active`|Visitor already has a bay|
|409|`version_changed`|Booking changed since it was shown|
|409|`wrong_state`|For example, cancel after check-in|
|409|`key_reused`|Same key with different details|
|409|`outside_window`|Request used too early|
|409|`site_closed`, `wrong_mode`, `batch_running`, `sequence_reused`|As named|
|410|`expired`|Hold or request has ended|
|413, 415|`too_large`, `unsupported_media`|File refused|
|422|`bad_time`, `bad_image`|Time or image not usable|
|429|`slow_down`|Limit reached, with waiting time|
|503|`unavailable`|Database busy or not ready; safe to retry with the same key|

Repeating a finished release or cancel by the same owner returns 200 with the current state. An unknown facility never opens another one.

## 7. Screen to contract map

|Screen control|Call|
|---|---|
|Sign reload|`GET /f/{facility}/sign`|
|Refresh|`GET availability`, `GET route`|
|Hold a space|`POST holds`|
|I have parked|`POST check-in`|
|Extend, Leave now, Cancel|`POST extend`, `release`, `cancel`|
|This bay is taken|`POST taken`|
|Plan a visit, Use my request|`POST requests`, `redeem`|
|I have a code|`POST recover`|
|Next snapshot, Reset|`POST replay/next`, `replay/reset`|
