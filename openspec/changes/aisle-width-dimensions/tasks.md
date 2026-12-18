# Tasks

## 1. Reference probe

- [x] 1.1 Export every `Open Wall - RX` face with its outward normal and midpoint from a sample view; verify the face count against a manual count in that view
- [x] 1.2 Shoot one ray per face and log the hit element, the distance and whether the hit carries a usable `Reference`; verify a dimension can be created from two hit references on both an island stand and a row of clustered stands

## 2. Detector prototype (offline, plain Python)

- [x] 2.1 Dump wall endpoints and room boundary loops from Test_Event; verify 61 walls, 30 unique Open walls after removing 4 duplicate elements, and 16 stand rooms
- [x] 2.2 Classify each side of an `Open Wall - RX` by testing a point just outside it against the room boundary polygons; verify every Open wall on Test_Event has exactly one aisle-facing side and the island stand's inside faces are stand-facing
- [x] 2.3 Pair parallel aisle-facing sides of Open walls that face each other with overlapping spans and a clear rectangle between; verify Test_Event gives 12 candidate pairs
- [x] 2.4 Merge contiguous equal-width pairs along one corridor into stretches; verify `prototype/aisle_detector.py` returns exactly 7 stretches — 9.0 x1, 5.0 x3, 4.0 x1, 3.0 x2 — and no stand interior
- [x] 2.5 Run the ported `dynamo/aisle_dimensions.py` through `prototype/stub_run.py` (faked Revit API) against the same geometry; verify run 1 creates 7 dimensions, run 2 creates 0 and keeps 7, and removing wall 386402 deletes only its dimension

## 3. Port the detector into the Dynamo script

- [ ] 3.1 Port side classification, pairing and stretch merging into a Dynamo Python node reading Revit wall curves and `GetBoundarySegments` loops, with duplicate walls ignored by centre line; verify it reproduces the prototype's 7 stretches on Test_Event
- [ ] 3.2 Confirm the 7 stretches with the model owner, including the three 5 m vs one 4 m difference from their note, and that venue-facing gaps stay excluded
- [ ] 3.3 Report aisle-facing Open sides with no opposite partner, Open walls whose two sides both read aisle-facing, and oblique walls skipped; verify each list is empty on Test_Event

## 4. Dimensions

- [ ] 4.1 Create each dimension from the two walls' overall-centre references (`<UniqueId>:-9999:1`) using the named dimension type; verify it reads centre to centre and uses the type's formatting
- [ ] 4.2 Place each dimension by sliding along its stretch against the bounding boxes already created; verify no two generated dimensions overlap on Test_Event
- [ ] 4.3 Report stretches left at their midpoint for want of a clear position; verify the count is zero on Test_Event, or that each is accounted for

## 5. Reconciliation

- [ ] 5.1 Identify created dimensions by the dedicated `Aisle Widths` type and the two walls each references (`Dimension.References`); verify a second run on an unchanged model reports keep equal to existing, delete 0, create 0
- [ ] 5.2 Reconcile existing typed dimensions against the desired stretches, creating only the missing and deleting only the stale; verify a moved wall leaves its dimension in place showing the new width
- [ ] 5.3 Verify adding a stand creates only the new dimensions, and deleting one removes only its own

## 6. Assembly and runbook

- [ ] 6.1 Wire the graph end to end with inputs for the dimension type name, merge tolerance and minimum stretch; verify it runs on the sample view with no manual input
- [x] 6.2 Write `docs/aisle-width-dimensions.md` covering the inputs, the pairing and placement rules, what a rerun touches and what the report lists; verify every documented input exists in the graph

## 7. Scale

- [ ] 7.1 Run against a model with more than 1000 stands; verify runtime and dimension count are recorded and that no dimension is orphaned after a second run

## Workflow follow-up

- Archive the change once the sample view and the scale run pass.
