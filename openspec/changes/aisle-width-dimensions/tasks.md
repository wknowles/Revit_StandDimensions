# Tasks

## 1. Reference probe

- [x] 1.1 Export every `Open Wall - RX` face with its outward normal and midpoint from a sample view; verify the face count against a manual count in that view
- [x] 1.2 Shoot one ray per face and log the hit element, the distance and whether the hit carries a usable `Reference`; verify a dimension can be created from two hit references on both an island stand and a row of clustered stands

## 2. Faces and pairing

- [x] 2.1 Keep every long face of an `Open Wall - RX` whose first ray hit is `Open Wall - RX` or a venue wall, listing faces whose hit is `Closed Wall - RX`; verify on Test_Event that 39 pairs result and every excluded face hit `Closed Wall - RX`
- [x] 2.2 Pair each retained face with the face opposite it; verify no face in a sample aisle appears in two pairs and no pair is emitted twice
- [x] 2.3 Record each pair's axial extent and its centre-to-centre width from each wall's overall centre; verify on Test_Event that all 39 centre-to-centre widths are round numbers (4.000, 5.000, 12.000 m and so on)
- [ ] 2.4 Drop island stand interiors: a gap whose axial clearance from its centre closes within about 2.5 m in at least one direction is inside a stand, not an aisle; verify the confirmed stand interior 386402-386404 is dropped and the confirmed 5.000 m aisle 386405-386425 is kept

## 3. Segmentation

- [ ] 3.1 Cut each aisle at every face endpoint on either side; verify a stand jutting into an aisle produces two stretches with distinct widths
- [ ] 3.2 Merge neighbouring stretches within the tolerance and drop stretches under the minimum, logging each drop; verify an unbroken aisle collapses to exactly one stretch

## 4. Qualifying gaps

- [ ] 4.1 Apply the open-to-open and open-to-venue rule; verify a closed-to-closed gap inside a cluster produces no dimension
- [ ] 4.2 Report every gap found with an open face on one side only; verify a deliberately mistyped stand face appears in that report instead of vanishing

## 5. Dimensions

- [ ] 5.1 Create a dimension from the two walls' overall-centre references using the named dimension type; verify the value equals the measured centre-to-centre width and the type's formatting shows
- [ ] 5.2 Place each dimension by sliding along its stretch against the bounding boxes already created; verify no two generated dimensions overlap on a dense sample
- [ ] 5.3 Report stretches left at their midpoint for want of a clear position; verify the count is zero on the sample, or that each is accounted for

## 6. Reconciliation

- [ ] 6.1 Stamp the face-pair key on each created dimension; verify the key reads back correctly on a second run
- [ ] 6.2 Diff desired against stamped, creating only the missing and deleting only the stale; verify a moved wall leaves its dimension in place showing the new width
- [ ] 6.3 Verify adding a stand creates only the new dimensions, and deleting one removes only its own

## 7. Assembly and runbook

- [ ] 7.1 Wire the graph end to end with inputs for the dimension type name, merge tolerance and minimum stretch; verify it runs on the sample view with no manual input
- [ ] 7.2 Write `docs/aisle-width-dimensions.md` covering the inputs, the pairing and placement rules, and what a rerun touches; verify every documented input exists in the graph

## 8. Scale

- [ ] 8.1 Run against a model with more than 1000 stands; verify runtime and dimension count are recorded and that no dimension is orphaned after a second run

## Workflow follow-up

- Archive the change once the sample view and the scale run pass.
