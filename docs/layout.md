# Facility model

Task 012 • snapshot `S-012` • approved in R1, 2026-12-26

**This is a made-up schematic. It is not the plan of any real mall.** A public map pin shows where a mall is, but nothing about its lanes or bays.

## 1. Main site: `demo-lot`, "B7 Demo Car Park (schematic)"

Two rows of five bays stand back to back, with a one-way aisle on each side. One raised camera can look along both rows.

```
                 (M)----->(X) Exit
               /  |  \
         6 m  /   |   \  6 m
            P5    |    Q5
            |A05  |  B05|
            P4    |    Q4
            |A04  |  B04|
  Zone A    P3    |    Q3   Zone B
   aisle    |A03  |  B03|   aisle
     ^      P2    |    Q2     ^
            |A02  |  B02|
            P1    |    Q1
            |A01  |  B01|
         4 m  \   |   /  4 m
               \  v  /
                 (J)
                  ^ 8 m
              (E) Entrance
```

The centre line M to J is the one-way return lane, 20 m. In a real site it would go around the bays; the drawing is simplified.

|From|To|Length|
|---|---|---|
|E|J|8|
|J|P1|4|
|P1→P2→P3→P4→P5|each step|2.5|
|P5|M|6|
|J|Q1|4|
|Q1→Q2→Q3→Q4→Q5|each step|2.5|
|Q5|M|6|
|M|X|5|
|M|J|20|

Lengths are **schematic metres**. They become real metres only if we measure a marked floor. All lanes are one-way as listed.

|Bay|Stop point|Distance from entrance|
|---|---|---|
|A01, B01|P1, Q1|12|
|A02, B02|P2, Q2|14.5|
|A03, B03|P3, Q3|17|
|A04, B04|P4, Q4|19.5|
|A05, B05|P5, Q5|22|

All ten are ordinary bays. The model also supports "restricted" bays, such as accessible bays. Those are never offered automatically.

## 2. Choosing a bay

1. Take the bays that pass the offer rule in [states.md](states.md).
2. Find the shortest permitted route from the entrance, or from the visitor's current aisle point after a taken-bay report.
3. Choose the smallest distance. **Ties go to the lower bay ID.** A03 and B03 are both 17 m, so A03 wins.
4. If no route exists, do not offer the bay.

Always choosing A on ties fills Zone A first. This is simple and predictable, and we record it as a limitation.

## 3. Directions

|Case|Text|
|---|---|
|A03|"At the junction turn left into Zone A. A03 is the third bay on your right."|
|B02|"At the junction turn right into Zone B. B02 is the second bay on your left."|
|A03 taken, B01 next|"Continue ahead, follow the return lane to the junction, then turn into Zone B. B01 is the first bay on your left."|
|Zone guidance only|"Zone B has spaces. Turn right at the junction."|
|Nothing offerable|"No spaces confirmed." with the exit arrow|

The bays lie between the aisles, so they are on the right in Zone A and on the left in Zone B. The highlighted path and the text come from the same route result, so they cannot disagree.

**When exact guidance is unreliable:** show the zone if at least one bay there is offerable. If the batch is stale, show no direction.

## 4. Worked cases

|Case|Result|
|---|---|
|Only A05 offerable|E→J→P1→…→P5, 22 m|
|A03 and B03 offerable|A03, by the tie rule|
|Lane P3→P4 closed|A04 and A05 unreachable and not offered; A01–A03 unaffected|
|Lane J→P1 closed|All of Zone A unreachable; Zone B used|
|After finding A05 taken, go to B01|P5→M→J→Q1, 30 m more|

## 5. Second site: `sample-two`, "Sample Site 2 (test data)"

Three bays, C01–C03, on one aisle: entrance to T1 5 m, then 2.5 m between stops, then exit. It proves that counts, holds and links never mix. Every table and request carries the facility name.

## 6. Layout file

|Part|Contents|
|---|---|
|Header|Facility, layout version, camera name, image size, reference image hash|
|Bays|ID, zone, kind, stop point, image polygon with at least 4 points, map rectangle|
|Nodes|ID, map position|
|Lanes|From, to, length, open or closed|

**Refuse the file if:** a bay ID repeats, a stop point does not exist, a length is zero or negative, a polygon crosses itself or leaves the image, two bay polygons overlap by more than 5%, the image size differs, or the facility is wrong.

Real polygon points need the reference photo, so they are set in task 029. There is no invented set here.
