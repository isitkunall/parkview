# Holds, stays and advance requests

Task 009 • snapshot `S-009` • approved in R1, 2026-12-26 • timing terms are in [states.md](states.md)

## 1. What we promise

|Thing|Meaning|Promise to the visitor|
|---|---|---|
|**Advance request**|"I plan to come." Linked to a site, not a bay|"Request received. **This does not reserve a space.** We check when you arrive."|
|**Hold**|One bay kept from other app users for 5 minutes|"A03 is held for you in this app until 10:07. **Another car can still park there.**"|
|**Stay**|The visitor says they have parked|"Your stay is set to end at 10:36."|

We cannot physically reserve a bay, because there is no gate. The camera sees **a car, not whose car**. Check-in is the visitor's own statement.

## 2. Limits

|Item|Value|
|---|---|
|Stay|15–240 whole minutes, default 60|
|Extension|5–120 whole minutes; total stay at most 360|
|Hold|5 minutes, not renewable|
|Arrival window|30 minutes long; starts 15 min to 24 h from now|
|Use a request|From 5 min before the window starts until it ends|
|Active hold or stay|One per visitor|
|Pending requests|Three per visitor|
|New holds|Six per visitor per hour|

**No capacity commitment.** Requests do not reduce the count, so nothing can be oversold.

## 3. Hold: steps inside one transaction

1. Start a write transaction. Other writers wait.
2. Mark lapsed holds as expired and set `recheck_after` for their bays.
3. If this request key was used before with the same content, return the earlier answer.
4. Refuse if the visitor already has a held or active bay.
5. Apply the offer rule and pick the nearest reachable bay. Ties go to the lower bay ID.
6. Save the hold. The database itself refuses a second active owner of the bay.
7. Commit, then reply.

**Choosing a bay (D-016):** a visitor may name one bay. The server holds it only if the offer rule allows it at that moment. If not, it answers `bay_taken` and holds nothing. It never swaps the bay without asking. With no bay named, step 5 decides. So an old map still cannot cause a wrong hold.

## 4. States

|From|Event|Condition|To|Bay needs new image?|
|---|---|---|---|---|
|–|Hold|Offerable bay, within limits|Held|–|
|Held|Check in|Owner, before expiry|Active|No|
|Held|Cancel|Owner|Cancelled|Yes|
|Held|5 minutes pass|–|Expired (no-show)|Yes|
|Held or Active|Report taken|Owner; Active only within 5 min of check-in|Moved or Ended|Yes|
|Active|Extend|Owner, limits, latest version|Active|No|
|Active|Release|Owner|Released|Yes|
|Active|Two vacant batches after departure|–|Closed by camera|Already seen|
|Pending request|Redeem|Owner, in window, bay offerable|Used, and a hold starts|–|
|Pending request|Redeem|No bay offerable|Stays pending|–|
|Pending request|Cancel or window ends|–|Cancelled or Lapsed|–|

## 5. Difficult cases

|Case|What happens|Message|
|---|---|---|
|Two phones, one bay|First commit wins|Loser: "That space was just taken. No other space is confirmed. Try again after the next image, due about 10:10."|
|Double tap or retry after a timeout|Same key returns the same hold|Same confirmation|
|Same key, different details|Refused|"This request changed. Please start again."|
|Late check-in|Refused, bay waits for an image|"Your hold ended at 10:07. Request a space again."|
|Unexpected car|Visitor reports it; one transaction ends the old hold and starts another|"A03 is taken. Go to B01."|
|No alternative|Old hold ends|"No other space is confirmed. Leave by the exit arrow or ask staff."|
|Two visitors reassigned to one bay|Same transaction rule|One moves, the other gets the no-space message|
|Overstay|Marked overdue, never freed by time|"Your planned time has passed. Extend or release."|
|Extension conflict|Two extensions sent from the same screen: the first counts|"Your stay already changed. Check the new time."|
|Walk-in without a phone|Sign gives a zone. The camera sees the car later|–|
|Lost connection|Bay, expiry and text route stay on screen; availability hides at its limit|"Offline. Your bay details are saved."|
|Site unavailable|No holds or redemptions|"This car park is not taking requests now."|
|Early or late arrival|Refused; request unchanged if early, lapsed if late|Shows the window|

Extensions do not clash with advance requests, because requests never own a bay.

A visitor is never sent back to a bay they just reported, because `recheck_after` blocks it until a newer image shows it vacant.

## 6. Proving ownership

- Each browser gets a random visitor cookie. Only its hash is stored.
- An advance request also shows a 10-character code to use in another browser. It is shown once and only its hash is stored.
- **Lost cookie, no code:** the visitor cannot manage the booking. A hold ends by itself. A stay needs the operator, or two vacant images after departure. No personal details are collected to recover it.
- Someone else with the code can manage the request. We state this next to the code.

## 7. Worked example: last bay

Only B02 is offerable. Both phones show "1 space available".

|Time|Phone 1|Phone 2|
|---|---|---|
|10:12:00.100|Taps "Hold a space"|–|
|10:12:00.120|–|Taps "Hold a space"|
|10:12:00.150|**B02 held until 10:17:00**|Waits for the first transaction|
|10:12:00.160|–|Rechecked: no bay. "That space was just taken."|
|10:12:01|Network drops; retry with the same key returns the same hold|–|

The sign shows "Full" or "No spaces confirmed" at its next reload, within 30 seconds.
