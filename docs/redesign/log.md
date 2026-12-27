# Redesign log

Plan: [plan.md](plan.md). A ruling is a small decision made while building, with its cost if it is wrong.

- Pre-flight: 081 `draw` feeds 083, 085, 088, 089 and 090. 082 `bay` feeds 083. 084 `pass_code` feeds 087. No conflict found.
- 078 Ruling: `scripts/upgrade.ps1` is written in 095 with the new package, because it cannot be tested before a package exists. Cost if wrong: none, nobody upgrades before 095.
