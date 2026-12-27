# Privacy, access and threats

Task 013 • snapshot `S-013` • approved in R1, 2026-12-26

## 1. Roles

|Action|Public|Visitor (own booking)|Operator|Device|
|---|---|---|---|---|
|See counts, map and sign|Yes|Yes|Yes|No|
|Hold a bay or send a request|Yes, becomes a visitor|Yes|No special right|No|
|Change a booking|No|**Own only**|End a stay for support, logged|No|
|Import, view or delete media|No|No|Yes|Send only|
|Run batches, replay, block bays|No|No|Yes|No|
|See evaluation exports|No|No|Yes|No|

A hard-to-guess address is never the only protection.

## 2. Data we hold

|Data|Personal?|Where|Kept for|
|---|---|---|---|
|Original photos and clips|Possibly, if a face or plate is visible|Private media folder|Until final assessment plus 30 days, then deleted|
|Images from the ESP32 or live tests|Possibly|Private media folder|7 days, unless chosen for evaluation|
|Blurred examples for the report|Checked by two people first|Evidence folder|With the project|
|Bay results and labels|No|Database, evaluation files|With the project|
|Visitor cookie and code|Hash only|Database|Removed 24 hours after the booking ends|
|Booking times and bay|Low, not linked to a person|Database|Visitor link removed after 24 hours; the rest kept for results|
|Technical logs|No codes, cookies, keys or images|Local log file|7 days|
|Pass code (D-017)|No. Worked out from the booking when needed|Not stored|–|
|Time of the first pass check|No|Database|With the booking|
|Picture of a pass|Possibly|**Never stored.** Read in memory|–|
|Backups|Same as the source|Local restricted folder|Last 3 copies; also covered by deletion|

**Never collected:** name, phone number, email, number plate, location or payment.

Consent and site permission are needed before filming (D-004). This plan is not legal advice; follow the college's and site's rules.

## 3. Boundaries and threats

|Boundary|Misuse|Protection|Test|Risk left|
|---|---|---|---|---|
|Phone → server|Change someone else's booking|Owner check on every action; same "not found" reply for others|Second session tries every action|Someone given the code can act|
|Phone → server|Hidden cross-site form|SameSite=Lax cookie and a form token|Post without a token|Low|
|Phone → server|Fill every bay with holds|One active per visitor, 6 per hour, 30 requests a minute per address|Repeated requests|**Clearing cookies gets round this.** Accepted for a local demo, not for public use|
|Browser → operator page|Guess the passphrase|Slow salted hash (scrypt), 5 tries then 15 min pause, 30 min idle logout|Repeated wrong tries|Shared passphrase among the team|
|Pass QR → anyone|Learn who parked where|The QR holds a code only. Another phone sees no details, and an invented code gives the same page|Open it in a second browser|A photo of a pass can be shown to staff by another person|
|Wi-Fi → operator page|Guess or read the passphrase|Operator pages are refused on the Wi-Fi address, whatever the Host header says (D-018)|Every operator address from another address|Someone at the laptop itself|
|Device → server|Forged or repeated image|Signature, rising sequence, time limits|Altered, repeated, late and future images|A stolen board exposes its key; replace it|
|Upload → disk|Harmful file or path|Type, size and decode check; server-made file names; not web-served|Bad files and names|A fault in the image library; keep it updated|
|Wi-Fi network|Reading traffic|Private hotspot with a strong password|Confirm no other devices joined|**Plain HTTP can be read by anyone on the network.** Do not reuse passwords|
|Host name|QR points to a fake address|Listed host names; address comes from settings|Changed Host header|Someone can still cover a printed QR|
|Error messages|Leak paths or secrets|Plain message with a request number|Force a failure|Low|
|Laptop|Theft or copied files|Windows sign-in, disk encryption if available, limited backups|Review|Depends on the owner|

## 4. Management credentials
- **Visitor cookie:** 256 random bits, HttpOnly, SameSite=Lax, 24 hours.
- **Request code:** 10 characters from 32 easily read symbols (50 random bits). Shown once. Ten wrong tries a minute per address are allowed.
- **Operator session:** random, separate from the visitor cookie.
- **Keys and passphrase:** local settings file, excluded from sharing. The example file has empty values, and the server refuses to start without real ones.

## 5. Local demo and internet are different

|Point|Local demo|Public internet|
|---|---|---|
|Network|Our hotspot|Unknown users|
|Transport|HTTP accepted, with the stated risk|HTTPS essential|
|Operator|One shared passphrase|Named accounts and stronger login|
|Abuse control|Basic limits|Much stronger|
|Decision|Allowed after testing|**Not permitted by this project**|

## 6. Deletion rules
- Delete media through one function that removes the file and marks the record. Bay results remain, without the picture.
- Remove the visitor link, not the booking row, so counts stay valid.
- Exports contain bay, times, results and trial numbers only.
- After restoring a backup, run retention again before use.
