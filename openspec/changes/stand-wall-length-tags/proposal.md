# Proposal

## Why

Every stand on the exhibition plan needs its drawn wall length readable on the sheet. Producing that with dimensions means a Dynamo graph that finds references, places lines, dedupes them and rebuilds them after each model edit. Revit tags already read a wall's built-in Length parameter and update their own text when the wall changes, so the same information needs no code and no rerun.

## What Changes

- Add a wall tag family that reports the wall's `Length` parameter, formatted in mm with no decimals.
- Fix the labelling rule: only `Open Walls - RX` walls (visitor-accessible stand exteriors) are tagged. `Closed Walls - RX` walls back onto another stand and are never tagged.
- Document the tagging workflow for a view: isolate the open-wall type, Tag All Not Tagged, restore.
- Document how to suppress the redundant tag on an island stand's opposite side without it coming back on the next tagging pass.
- Drop the Dynamo approach entirely: no dimensions, no reference probing, no stamped elements, nothing to re-run.

## Capabilities

### New Capabilities

- `stand-wall-length-labels`: what a stand wall carries on a plan view, which walls qualify, what the printed number means, and how labels survive model edits and repeated tagging.

### Modified Capabilities

None.

## Impact

- New family `Stand - Wall Length.rfa`, loaded into the exhibition project and its template.
- Plan views of the exhibition gain tag instances on open stand walls.
- Project Units > Length rounding and unit format apply to the tag text, shared with any dimensions in the file.
- No API, no Dynamo, no add-ins, no schedule changes.
