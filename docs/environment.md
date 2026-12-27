# Search distance and environmental result

Tasks 062 and 063 • 2026-12-27 • rules fixed earlier in [metrics.md](metrics.md)

## Main findings
1. **The median saving is 0 m. By our own rule, this is reported as no benefit.**
2. The mean is positive because a few trips avoid a full extra loop of 40 m. Some trips get longer.
3. **We make no CO₂ claim.** Distances are on a made-up plan, not measured metres.

## How the trips were compared
Each trial runs the same situation twice: once without guidance and once with it. The unguided driver picks a zone by a fixed random draw, takes the first empty bay, and tries the other zone if needed. The guided driver goes to the recommended bay, and continues along the aisle if it is taken.

All distances are **schematic metres**. Saving = unguided minus guided, so a negative number is a loss.

## Trips on the real unseen days
Real labels and real camera errors. The drivers are still invented.

|Set|Trials|Both parked|Median|Mean|Middle half|Worst|Shorter|Same|Longer|Guidance failed|
|---|---|---|---|---|---|---|---|---|---|---|
|5 minutes|414|237|0|3.44|0 to 2.5|-40|26.2%|69.6%|4.2%|23.7%|
|10 minutes|412|236|0|2.78|0 to 0.625|-42.5|25.0%|69.9%|5.1%|28.5%|

At 5 minutes the other 177 trials ended without two parked cars:
- 82: neither driver found a bay.
- 79: the sign said full and there was no bay. The guided driver was spared the trip, but may search elsewhere, which we did not measure.
- **15: the sign said full, but a bay was free on arrival.** Guidance cost these drivers a space.
- 1: only the unguided driver parked.

## Simulated trips, 5 minutes
200 made-up situations. The 10-minute results are almost the same and are in the files.

|Set|Trials|Both parked|Median|Mean|Middle half|Worst|Shorter|Same|Longer|Guidance failed|
|---|---|---|---|---|---|---|---|---|---|---|
|30% full|50|50|0|0.7|0 to 0|0|18.0%|82.0%|0.0%|2.0%|
|60% full|50|50|0|0.95|0 to 1.875|-2.5|26.0%|68.0%|6.0%|4.0%|
|90% full|50|48|0|15.52|0 to 40|-40|41.7%|50.0%|8.3%|10.0%|
|100% full|50|3|0|13.33|0 to 20|0|33.3%|66.7%|0.0%|85.7%|

Guidance helps most when the car park is nearly full, and hardly at all when it is empty. **The simulation is too kind:** it spreads camera errors evenly, while real errors stay on the same bay for an hour. That is why its failure rate is about 5% and the real one is about 24%.

## Fuel and CO₂
**Withheld.** Nobody measured a real distance or a car standing with its engine on, so a gram figure would look more certain than it is.

The formulas are built and tested for later use with measured metres. The worked example in metrics.md is reproduced: 40 m less gives 4.9 g, and 10 s less idling gives 5.0 to 12.3 g. A longer trip gives a negative number. Moving time is never charged as idling.

## What may be said in the report
- "On 237 replayed trips, guidance did not change the typical trip. The average trip was 3.4 schematic metres shorter."
- Not: "The system saves fuel or CO₂."

## To make a real claim
Mark a floor to scale, drive or push a toy car through at least 12 paired trials, and measure distance and standing time.

## Files
[Summary](../evidence/data/062-trials.json) • [real days](../evidence/data/062-real-days.csv) • [simulated](../evidence/data/062-simulated.csv) • made by `parking/study.py`; two runs gave identical files.
