# Redesign log

Plan: [plan.md](plan.md). A ruling is a small decision made while building, with its cost if it is wrong.

- Pre-flight: 081 `draw` feeds 083, 085, 088, 089 and 090. 082 `bay` feeds 083. 084 `pass_code` feeds 087. No conflict found.
- 078 Ruling: `scripts/upgrade.ps1` is written in 095 with the new package, because it cannot be tested before a package exists. Cost if wrong: none, nobody upgrades before 095.
- 080 Ruling: the band says "Demo with stored photos, simulated time 10:05". The old text "Replay" meant nothing to a visitor. Cost if wrong: one line of text.
- 080 Ruling: names shown to people lose " (schematic)". The database keeps the full name. Cost: none.
- 081 Ruling: only the demo car park has a full drawing. Another layout gets a plain drawing made from its data. Cost: a second site looks simpler.
- 083 Ruling: a tap on the map shows a small bar with "Hold A05" on phones, because the form is below the map. Cost: one extra element.
- 083 Ruling: the zone directions are folded, and the dotted zone guide hides when a bay is chosen. It could lead to the other zone. Cost: one more tap for people who do not book.
- 083 Ruling: an open page brings in a new result within 30 seconds and keeps the visitor's choice. Cost: one small request every 30 seconds.
- 087 Ruling: the picture of a pass is read by OpenCV on the laptop, not in the browser. Cost: none, the laptop is the server.
- 090 Ruling: the hero shows one stored check from the calibration photos, and the map below it shows the current state. Cost: a visitor may compare the two.
- 090 Ruling: no special stop for a hidden tab, because the opening ends by itself after about 8 seconds. Cost: none seen.
- 093 Ruling: on phones the results table becomes blocks with every number. Cost: a longer page.
- 094 Ruling: several planned tests have shorter names or were joined. The list of journeys in result.md uses the real names. Cost: none.
- Final review: self-review by Claude. A team member should review before the branch is merged.
