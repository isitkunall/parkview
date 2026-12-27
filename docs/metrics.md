# Evaluation rules

Task 005 • snapshot `S-005` • **all targets are proposed.** Detection targets may be revised once, through a decision record, after the pilot and before the unseen sessions are opened (D-005).

## 1. Detection

Each labelled bay in each image is one **bay-observation**. Labels: vacant, occupied, or unusable (a person cannot tell). Unusable items are counted and reported, but left out of the formulas.

|Truth|Predicted vacant|Predicted occupied|Uncertain|
|---|---|---|---|
|Vacant|VV|VO|VU|
|Occupied|OV (**false offer**)|OO|OU|

|Metric|Formula|Target|Why|
|---|---|---|---|
|Vacant precision|VV ÷ (VV + OV)|≥ 95%|At most 1 in 20 vacant results is wrong|
|Occupied bays wrongly offered|OV ÷ (OV + OO + OU)|≤ 2%|The costliest error for a driver|
|Coverage|(VV + VO + OV + OO) ÷ all|≥ 85%|Prevents hiding behind "uncertain"|
|Vacant bays found|VV ÷ (VV + VO + VU)|≥ 80%|Prevents never offering anything|

**All four must pass.** An all-uncertain system fails coverage and vacant bays found. If a denominator is zero, report "undefined", never 0% or 100%, and the target is not met.

**Worked example (hypothetical):** 100 bay-observations: VV 40, VO 3, VU 7, OV 2, OO 44, OU 4.
- Vacant precision 40 ÷ 42 = 95.2%, pass
- Wrongly offered 2 ÷ 50 = 4.0%, **fail**
- Coverage 89 ÷ 100 = 89.0%, pass
- Vacant found 40 ÷ 50 = 80.0%, pass
- **Overall: fail**

### Data split
- Split by **recording session**, never by image. A session is one continuous camera setup on one occasion.
- At least 3 calibration and 3 unseen sessions, on different days or clearly different conditions.
- Unseen set: at least 300 usable bay-observations, with at least 100 vacant and 100 occupied.
- Images of the same bay minutes apart are related, so always report results per session as well.
- Two people label independently. Settle differences before seeing predictions. Report agreement.
- Open the unseen sessions once.
- Public dataset results are reported separately and never mixed with ours.

With zero wrong offers in 100 occupied observations, the true rate could still be about 3%. Small samples cannot prove safety.

## 2. Timing
|Item|Value|Reason|
|---|---|---|
|Default interval|5 minutes|Shorter information age; processing uses little of the interval|
|Comparison interval|10 minutes|Required comparison|
|Usable age limit|Interval + 2 minutes: **7 or 12**|Allows for a slightly late batch, but not a missed one|
|Still and clip processing|95% within 20 s and 60 s|Leaves most of the interval free|
|Hold and page response|95% within 500 ms and 1 s|Feels immediate on a phone|

Measure with at least 100 requests or 20 batches on the named laptop. Report median, 95th percentile, count and peak memory.

## 3. Two different errors
Compare the prediction with truth at **capture time** and again at **arrival time**.

|At capture|At arrival|Counted as|
|---|---|---|
|Correct vacant|Vacant|Good guidance|
|Correct vacant|Occupied|**Changed after capture**|
|Wrong vacant|Occupied|**Detection error**|
|Wrong vacant|Vacant|Lucky; still a detection error|

If we have no independent labels between images, arrival results are **simulated** and cannot support a claim about real parking turnover.

## 4. Paired search trials

One trial is one scenario run twice, with the same layout, start, occupancy, later changes and driver preference. Only guidance differs.

**Unguided rule, fixed in advance:** at the junction turn to the preferred zone (chosen by a seeded 50:50 draw), take the first empty bay passed, otherwise go around to the other zone. Leave after both zones have been tried once.

**Guided rule:** go to the recommended bay. If it is taken, continue along that aisle, then use the unguided rule. If the sign says full, do not enter. If it says unknown, use the unguided rule.

|Item|Plan|
|---|---|
|Simulated trials|200 per interval: 50 each at 30%, 60%, 90% and 100% occupied|
|Why 200|50 per level shows spread; it is a fixed budget, not a power calculation|
|Physical trials|12 on a marked floor or tabletop if possible, reported separately|
|Stopping|Run the full number. No early stopping and no removed trials|
|Main result|Median paired difference in metres, unguided minus guided|
|Also report|Mean, quartiles, worst case, share worse, share unchanged|
|Failed guidance|Recommended bay occupied on arrival ÷ guided bay arrivals|
|Unfinished trips|Counted separately, with distance to exit|

**100% occupied:** report separately. The guided driver avoids entering, but may search elsewhere, and we do not measure that.

**Decision rule:** more than 10% failed guidance means switch to zone guidance. A median saving of zero or less is reported as no benefit.

|Trial|Seed|Level|Interval|Arm|Preferred zone|Distance m|Moving s|Stopped, engine on s|Rerouted|Outcome|Missing or notes|
|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | | |

## 5. Fuel and CO₂

|Factor|Value|Source|Limit|
|---|---|---|---|
|CO₂ per litre of petrol|2.348 kg/L (8,887 g per US gallon ÷ 3.785)|[US EPA](https://www.epa.gov/energy/greenhouse-gas-equivalencies-calculator-calculations-and-references)|Fuel burnt only|
|Idling fuel|0.2–0.5 US gal/h, or 0.76–1.89 L/h|[Argonne](https://afdc.energy.gov/files/u/publication/which_is_greener.pdf)|Passenger cars across sizes; US tests, not Indian cars|
|Moving CO₂|121.3 g/km|[ICCT, India FY 2020–21](https://theicct.org/publication/fuel-consumption-from-new-passenger-cars-in-india-manufacturers-performance-in-fiscal-year-2020-21/)|New cars, all fuels, test cycle. Slow parking movement probably uses more per km|

```
moving CO2 (g)  = distance saved (km) x 121.3
idling CO2 (g)  = stopped engine-on time saved (h) x idle rate (L/h) x 2348
total CO2 (g)   = moving + idling
```

Time is either moving or stopped, **never both**. Moving time must not be charged as idling. Negative savings stay negative. If stopped time was not observed, leave the idling part out.

**Hypothetical example:** 40 m less driving and 10 s less stopped with the engine on.
- Moving: 0.040 × 121.3 = 4.9 g
- Idling: (10 ÷ 3600) × 0.76 to 1.89 × 2348 = 4.9 to 12.3 g
- Total: **about 10 to 17 g CO₂**, an estimate and not a measurement

One trip saves very little. We will not scale this up to a mall or a city.

**When to report only distance or time:** if the schematic has no measured real length, call distances "schematic metres" and do not present CO₂ as a real saving. If the baseline is zero, do not give a percentage.
