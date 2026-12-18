# Design

## Context

See proposal.md for motivation. Constraints that shape the approach:

- Aisles are empty space. Only wall faces and the stand rooms describe them.
- `Test_Event` is the reference model. Its dumped geometry (`dynamo/dump_plan.py` output): an L-shaped hall with 61 wall elements, of which 30 unique `Open Wall - RX` after removing 4 duplicated elements, 21 `Closed Wall - RX` and 6 `RX - Generic Venue Wall`; 16 stand rooms, all rectangles. Seven aisles exist in it.
- Ground truth from the model owner: aisles are 9, 5, 5, 5, 4, 3, 3 m wide (their note said 9, 5×2, 4×2, 3×2; the geometry gives three 5 m and one 4 m — the list of seven stands as the check).
- Venue walls bound the hall; gaps between a stand and a venue wall are not aisles.
- Dimensions must read wall centre to wall centre, take their formatting from a named dimension type, and a rerun must keep unchanged dimensions.

## Goals / Non-Goals

**Goals:**
- Derive every aisle stretch from model geometry alone, with no drawn input, selection or per-aisle setup.
- Place dimensions that read cleanly together, and refresh them cheaply on each layout revision.

**Non-Goals:**
- Minimum clear width per aisle, the pinch point. Deferred.
- Non-orthogonal stand layouts. Pairing works in the wall's own frame, but oblique geometry is reported as skipped rather than dimensioned.
- Anything outside the active view.

## Decisions

**Aisles are stand-to-stand gaps bounded by `Open Wall - RX` faces.** A candidate gap is two parallel `Open Wall - RX` walls whose facing sides are outside every room, whose spans overlap, and whose rectangle between them contains no other wall. Venue-facing gaps are excluded: including them adds the south perimeter strip, the venue notch gaps and the open east side, which breaks the seven-aisle count. Closed walls never bound an aisle.

Rejected: rays from wall midpoints, the first method tried. On Test_Event it reported 28 stretches against 7 aisles: no 3 m stretch, a single 4 m one that is a stand interior, nine 5 m ones, and widths up to 22 m. A midpoint ray only finds a gap when the opposite wall sits squarely across that midpoint, so staggered walls never pair; and where the opposite side is open at a junction the ray runs across the open space into a venue wall, which is where the 11–22 m artifacts came from.

**Side classification from room boundary polygons.** Every `Open Wall - RX` wall has two sides. A probe point 50 mm outside a side is tested against the room boundary loops returned by `GetBoundarySegments`: inside a room the side is stand-facing; outside every room it is aisle-facing. This is what excludes the inside of an island stand, all of whose walls are `Open Wall - RX`. `GetRoomAtPoint` was tried first and returned wrong answers on Test_Event (16 of 39 gaps sampled in-room, venue-facing gaps included), so the explicit boundary polygons are used instead. A wall's hit type is not used: an open wall's inside face looks at another open wall across an island stand.

**Duplicate wall elements are removed by geometry.** Test_Event carries four duplicated `Open Wall - RX` elements on one stand column (386744, 386749, 386753, 386757). Sides are deduplicated by rounded centre line before pairing so a duplicate never produces a second dimension.

**Segmentation merges contiguous equal-width pairs along one corridor.** Pairs sharing both wall lines are grouped. Spans that touch or overlap and whose widths agree within 10 mm merge into one stretch; stretches under 500 mm are dropped. A junction where the opposite wall is absent splits the corridor: the vertical 5 m corridor between the left column and the middle block gives two stretches (y 0.179–4.179 and y 9.179–16.179) because its west wall is missing at the junction with the horizontal 5 m aisle.

**Offline prototype validated before porting.** `prototype/aisle_detector.py` carries the dumped Test_Event geometry and the detector in plain Python. It returns exactly seven stretches:

| width | corridor | span | walls |
|---|---|---|---|
| 5.0 m | horizontal, y 4.179–9.179 | x 2.820–6.820 | 386402, 387995 |
| 3.0 m | horizontal, y 16.179–19.179 | x 11.820–19.820 | 386544, 387794 |
| 3.0 m | horizontal, y 22.179–25.179 | x 11.820–19.820 | 387796, 388171 |
| 9.0 m | horizontal, y 16.179–25.179 | x 23.820–26.820 | 386756, 388171 |
| 5.0 m | vertical, x 6.820–11.820 | y 0.179–4.179 | 386405, 386425 |
| 5.0 m | vertical, x 6.820–11.820 | y 9.179–16.179 | 387996, 386526, 386545 |
| 4.0 m | vertical, x 19.820–23.820 | y 0.179–16.179 | 386705, 387067 |

The Dynamo script ports this logic; it does not experiment against Revit.

**Dimensions measure wall centre to wall centre.** The UI setting "Prefer: wall centerlines" only governs interactive picking; the API supplies explicit references, which are normally faces, and face references give 3.995 m for a nominal 4 m bay with 5 mm walls. A wall's overall-centre reference is reachable through its stable representation, `Reference.ParseFromStableRepresentation(doc, "<UniqueId>:-9999:1")`, where `-9999` marks the synthetic wall reference and `1` is the overall centre. Verified on Revit 2027: two test dimensions built from those references read 4.000 m and 14.000 m exactly. Rejected: face references plus text override (loses automatic update), and a reference plane at each centreline (extra elements to create, track and clean up).

**Reconcile by dimension type and referenced walls instead of rebuilding.** The named dimension type belongs to the script. A rerun collects every dimension of that type in the view, reads the two walls each references from `Dimension.References` (`Reference.ElementId`), and matches that wall pair to the stretch anchor: matches are kept, every other dimension of the type is deleted, and stretches with no match are created. A dimension between two references follows those references, so a wall that moves or resizes needs no intervention; rebuilding would discard manual position adjustments. Rejected: stamping the key in Comments — the first live run showed Revit 2027 dimensions have neither Comments nor Mark (`get_Parameter` and `LookupParameter` return None), so the type plus the references are the marker.

**Overlap avoided by sliding within the stretch.** A stretch has slack along its axis, so candidate positions are tried outward from its midpoint and accepted when the dimension's bounding box clears the boxes of dimensions already placed in the run. Rejected: global layout optimisation (unnecessary), and accepting overlap.

**Dimension type injected by name.** The graph looks the type up and fails loudly if it is missing. It never sets units, rounding or text size; Project Units and the type own those.

**Both directions in one pass, axis derived from wall orientation.** Aisle orientation comes from the wall pair; nothing tells the graph which way aisles run.

## Risks / Trade-offs

- **A stand face mistyped as `Closed Wall - RX` loses its aisle silently.** Closed walls never pair, so the aisle disappears from the set. -> Mitigation: the run lists every aisle-facing `Open Wall - RX` side that found no opposite partner, and every `Open Wall - RX` wall whose two sides both read aisle-facing (a stand missing its room), so mistyped faces and missing rooms surface in the output.
- **A wall element that borders more than one stand.** Side classification probes one point at the wall midpoint; a wall spanning two stands with different sides would be misjudged. -> Assumption in Test_Event: every wall belongs to one stand. Report if a wall's two ends disagree.
- **A stand with no room makes its inside faces read aisle-facing**, so the stand could be paired as an aisle against the stand opposite. -> Mitigation: flagged by the both-sides-aisle-facing report above.
- **Crowded junctions may leave a stretch with no clear position.** -> Mitigation: placed at the midpoint and listed in the output.
- **The centreline reference depends on an undocumented stable-representation code.** Resolved for Revit 2027 by the 4.000 m / 14.000 m test; any wall that fails to parse is still reported.
- **Hundreds of dimensions slow the view.** -> Mitigation: one dimension per stretch, not per stand, and the separate dimension type lets the view filter or halve them.
- **A replaced wall invalidates its reference.** -> Mitigation: the key holds wall ids, so a replaced wall reads as stale and the dimension is rebuilt.
- **Aisle dimensions compete with stand tags in the same space.** -> Mitigation: separate dimension type; the graph may optionally treat existing tags as obstacles.
