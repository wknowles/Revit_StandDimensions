# Proposal

## Why

Aisle widths have to be printed on the exhibition plan, and an aisle is empty space: there is no element to attach a dimension to, so nothing about it is discoverable by picking. With more than 1000 stands per event, dimensioning the gaps by hand is not an option, and it would have to be redone on every layout revision.

The gaps are derivable, though. Aisle width only changes where a bounding wall begins or ends, so the stand geometry alone yields every constant-width stretch of every aisle, with no drawing, no selection and no user input.

## What Changes

- Add a Dynamo graph that, on the active view, derives every aisle stretch and places one dimension per stretch showing the width from wall centre to wall centre.
- Bounding rule: a stretch qualifies when both bounding walls are `Open Wall - RX` and the facing side of each lies outside every stand room. Space inside a stand, space between stand backs and gaps to a venue wall are never dimensioned.
- Cut each aisle at every bounding-face end, merge neighbouring stretches of equal width, and drop stretches too short to read.
- Place each dimension so generated dimensions do not overlap each other, sliding within the stretch to find a clear position.
- On rerun, reconcile instead of rebuilding: keep dimensions whose face pair is unchanged, create the new ones, delete the stale ones.
- Take the dimension type by name so formatting stays in Project Units and the aisle dimensions can look different from stand dimensions.

## Capabilities

### New Capabilities

- `aisle-width-dimensions`: which empty spaces count as aisles, how a continuous aisle is divided into dimensioned stretches, how the dimensions are placed and formatted, and what a rerun changes.

### Modified Capabilities

None.

## Impact

- Plan views gain dimension elements inside the aisles.
- Requires a dimension type for aisle widths to exist in the project; the graph references it by name.
- Runs through the Revit API from a Dynamo Python node; ray casting and dimension creation mean runtime scales with the number of qualifying faces, not with the view size.
- No changes to model elements, room parameters or the stand wall tags.
