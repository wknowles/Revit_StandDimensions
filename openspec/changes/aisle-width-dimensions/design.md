# Design

## Context

See proposal.md for motivation. Constraints that shape the approach:

- Aisles are empty space; only walls can be measured, so every decision here starts from wall faces.
- Two stand wall types, `Open Wall - RX` and `Closed Wall - RX`, plus `RX - Generic Venue Wall` at the hall boundary. The type combination is what separates an accessible aisle from the dead space inside a cluster.
- Stands carry their parameters on rooms, but a room boundary in this model does not follow the open walls, so rooms cannot be used to classify a face as aisle-facing or stand-facing.
- 1000+ stands. Anything that scales with the number of faces per view has to survive that number.
- Dimensions are view-specific, and their formatting is owned by the dimension type, not by the code that creates them.

Probe result, against a 43-wall test model on Revit 2027:

- `NewDimension` accepts two references taken from ray hits, so the approach is sound. Two test dimensions were created and both read the expected 4 m.
- Type names are singular: `Open Wall - RX` and `Closed Wall - RX`. The venue type is `RX - Generic Venue Wall`, and the test model contains no walls of it.
- 86 long faces from 43 walls, no face without a reference, 86 end caps skipped. Both faces of every wall were probed, and every ray that hit anything hit at roughly 4 m whether it started from the aisle side or the stand side. The ray alone cannot say which side it left from, which is the problem the face classification below exists to solve.
- Walls in this model are a few millimetres thick, so a clear width is within a few millimetres of the centre-line distance.
- Centre-to-centre dimension test: `Reference.ParseFromStableRepresentation(doc, "<UniqueId>:-9999:1")` parses on Revit 2027 and yields usable references. Two test dimensions read 4.000 m and 14.000 m exactly, matching the centre-to-centre widths.
- Room sampling at the middle of a gap is not reliable on the test model: 16 of 39 pairs, including venue-facing gaps 9 to 17 m wide, sample inside a room at all three points. Room boundaries there do not describe the stands.
- Axial clearance from the gap centre along the corridor, both ways, separates the confirmed stand interior 386402-386404 (1.998/1.998 m) from the confirmed 5.000 m aisle 386405-386425 (27.848/6.848 m). Six pairs show a clearance under 2.5 m in one direction and are candidates for stand interiors: the 4.000, 12.000, 19.000 and 22.000 m stretches on corridors X y=182 and Y y=-23818.
- Ground truth from the model owner on Test_Event: 7 aisles, widths 9, 5, 5, 4, 4, 3, 3 m. Midpoint-ray pairing reports 28 stretches: no 3 m stretch at all, a single 4 m one (a confirmed stand interior), and nine stretches reading 5 m. So the midpoint ray both over-generates stand interiors and open space and misses aisles whose opposite wall is staggered rather than directly opposite the wall midpoint. The pairing method is under redesign; `dynamo/dump_plan.py` dumps wall endpoints and room boundaries so the replacement detector can be built and tested offline against these seven known aisles.

## Goals / Non-Goals

**Goals:**
- Derive every dimensioned stretch from geometry alone, with no drawn input, selection or per-aisle setup.
- Place dimensions that read cleanly together, and refresh them cheaply on each layout revision.

**Non-Goals:**
- Minimum clear width per aisle, the pinch point. That needs a distance field and is deferred.
- Per-stand or per-room attribution of widths; the output is dimensions, not data.
- Non-orthogonal or curved stands.
- Anything outside the active view.

## Decisions

**Aisle-facing faces classified by what the ray hits.** Every long face of an `Open Wall - RX` wall casts a ray. The face belongs to an aisle when the first wall hit is `Open Wall - RX` or a venue wall, and does not when the hit is `Closed Wall - RX`. The wall type opposite is the signal: an aisle is open on both sides, while a face backing onto another stand sees a closed wall. Rejected: room membership. Tried after the first probe, sampling 100 mm outside each face with `GetRoomAtPoint`: in the test model a room boundary does not follow the open walls, so the 5 m aisle between walls 386405 and 386425 read as stand-facing on one side, and the classifier dropped real aisles. Rooms exist, but they are not geometrically tight enough to classify faces.

**Ray casting from aisle-facing faces, using the hit reference.** For each retained face, shoot a ray from its midpoint along its outward normal; the first hit gives both the opposing face and the distance, and the hit carries the `Reference` a dimension needs. Pairing and reference acquisition in one operation, which is why this beats every alternative. Rejected: drawn centrelines (manual input the user rejected), distance-field sampling (gives widths but no references for dimensions).

**Segmentation by breakpoints, not by sampling.** Width can only change where a bounding face begins or ends, so the cut points are exactly the face endpoints, and every resulting interval has one width by construction. Deterministic, no sampling tolerance, no missed pinch between samples. Rejected: sampling widths along the aisle at fixed intervals and detecting changes, which needs a tolerance on a measurement that is exact.

**Merge and minimum thresholds as inputs.** Neighbouring stretches count as equal within 10 mm, and stretches under 500 mm are dropped. Both are graph inputs rather than constants, because the right values are a drawing decision.

**Reconcile by face-pair key instead of rebuilding.** Each created dimension is stamped in its Comments with the pair of faces it spans. A rerun diffs the desired set against the stamped set. Rationale: a dimension between two references follows those references, so a wall that moves or resizes needs no intervention at all; rebuilding would discard manual position adjustments and recreate hundreds of elements for no gain. Rejected: stamp-and-rebuild, which was the earlier default for stand dimensions and is simpler but strictly worse here.

**Overlap avoided by sliding within the stretch.** A stretch has slack along its axis, so candidate positions are tried outward from its midpoint, and each candidate is accepted when its bounding box clears the boxes of dimensions already placed in the run. Greedy, order-dependent and cheap. Rejected: global layout optimisation (unnecessary), and accepting overlap (the user asked for none).

**Dimension type injected by name.** The graph looks the type up and fails loudly if it is missing. It never sets units, rounding or text size; Project Units and the type own those.

**Both directions in one pass, axis derived from wall orientation.** Aisle orientation comes from grouping faces by direction; nothing tells the graph which way aisles run.

**Dimensions measure wall centre to wall centre.** The UI setting "Prefer: wall centerlines" only governs interactive picking; the API supplies explicit references, which are normally faces, and face references give 3.995 m for a nominal 4 m bay with 5 mm walls. A wall's overall-centre reference is still reachable through its stable representation, `Reference.ParseFromStableRepresentation(doc, "<UniqueId>:-9999:1")`, where `-9999` marks the synthetic wall reference and `1` is the overall centre. Dimensions are created from those two references, and the measured width for segmentation, comparison and reporting is the centre-to-centre distance taken from each wall's geometric centre. Rejected: face references plus text override (loses automatic update), and a reference plane at each centreline (extra elements to create, track and clean up).

## Risks / Trade-offs

- **A stand face mistyped as `Closed Wall - RX` loses its aisle silently.** Same failure as the tag change. -> Mitigation: the run reports every gap it skipped because one side was closed, so a mistyped face surfaces rather than vanishing.
- **Two open walls facing each other across a stand's own interior read as an aisle.** An island stand whose walls are all `Open Wall - RX` has interior faces that hit open walls, which the type rule cannot tell from a real aisle. -> Mitigation: the spec's stand-interior scenario. The test model's 386402-386404 pair at 3.993 m is the case to check; if it is a stand interior, a tiebreaker is needed.
- **References from ray hits may not be usable by `NewDimension`.** Resolved by the probe: 0 faces lacked a reference and two dimensions were created and read correctly.
- **The centreline reference depends on an undocumented stable-representation code.** Code `1` is the overall centre of the wall on a simple wall; it may differ on complex multi-layer walls. -> Resolved for Revit 2027: two test dimensions built from centre references read 4.000 m and 14.000 m exactly. Any wall that fails to parse is still reported.
- **The venue type may differ between models.** The test model had none; `RX - Generic Venue Wall` is the configured name. -> Mitigation: the type names are graph inputs, and the run fails loudly if a configured name matches nothing.
- **Non-orthogonal stands produce meaningless stretches.** -> Mitigation: detected and reported as skipped rather than dimensioned wrongly.
- **Crowded junctions may leave a stretch with no clear position.** -> Mitigation: placed at the midpoint and listed in the output; the count is the signal.
- **Ray count scales with open faces.** A 1000-stand hall is tens of thousands of rays. -> Mitigation: measure runtime in the scale task; rays are per face, not per sample, so this stays linear in stands.
- **Hundreds of dimensions slow the view.** -> Mitigation: one dimension per stretch, not per stand, and the separate dimension type lets the view filter or halve them.
- **A replaced wall invalidates its reference.** -> Mitigation: the key holds element ids, so a replaced wall reads as stale and the dimension is rebuilt.
- **Aisle dimensions compete with stand tags in the same space.** -> Mitigation: separate dimension type; the graph may optionally treat existing tags as obstacles.
