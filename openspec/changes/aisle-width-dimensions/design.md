# Design

## Context

See proposal.md for motivation. Constraints that shape the approach:

- Aisles are empty space; only walls can be measured, so every decision here starts from wall faces.
- Two stand wall types, `Open Wall - RX` and `Closed Wall - RX`, plus `RX - Generic Venue Wall` at the hall boundary. The type combination is what separates an accessible aisle from the dead space inside a cluster.
- Stands carry their parameters on rooms; rooms are the only reliable way to tell a face looking into its own stand from a face looking into an aisle.
- 1000+ stands. Anything that scales with the number of faces per view has to survive that number.
- Dimensions are view-specific, and their formatting is owned by the dimension type, not by the code that creates them.

Probe result, against a 43-wall test model on Revit 2027:

- `NewDimension` accepts two references taken from ray hits, so the approach is sound. Two test dimensions were created and both read the expected 4 m.
- Type names are singular: `Open Wall - RX` and `Closed Wall - RX`. The venue type is `RX - Generic Venue Wall`, and the test model contains no walls of it.
- 86 long faces from 43 walls, no face without a reference, 86 end caps skipped. Both faces of every wall were probed, and every ray that hit anything hit at roughly 4 m whether it started from the aisle side or the stand side. The ray alone cannot say which side it left from, which is the problem the face classification below exists to solve.
- Walls in this model are a few millimetres thick, so a clear width is within a few millimetres of the centre-line distance.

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

**Aisle-facing faces classified by room membership.** Every wall has two long faces and the ray cannot say which side it left from, so each face is tested first: a point 100 mm along its outward normal, then `GetRoomAtPoint`. A room there means the face looks into its own stand and is dropped; no room means it looks into circulation and is kept. Rooms already exist for every stand, this costs one lookup per face, and it turns "space between stands" into something the model can answer. Rejected: deciding by what the ray hits, which cannot work, since a face looking into its own 4 m stand and a face looking across a 4 m aisle return the same distance and the same wall types.

**Ray casting from aisle-facing faces, using the hit reference.** For each retained face, shoot a ray from its midpoint along its outward normal; the first hit gives both the opposing face and the distance, and the hit carries the `Reference` a dimension needs. Pairing and reference acquisition in one operation, which is why this beats every alternative. Rejected: drawn centrelines (manual input the user rejected), distance-field sampling (gives widths but no references for dimensions).

**Segmentation by breakpoints, not by sampling.** Width can only change where a bounding face begins or ends, so the cut points are exactly the face endpoints, and every resulting interval has one width by construction. Deterministic, no sampling tolerance, no missed pinch between samples. Rejected: sampling widths along the aisle at fixed intervals and detecting changes, which needs a tolerance on a measurement that is exact.

**Merge and minimum thresholds as inputs.** Neighbouring stretches count as equal within 10 mm, and stretches under 500 mm are dropped. Both are graph inputs rather than constants, because the right values are a drawing decision.

**Reconcile by face-pair key instead of rebuilding.** Each created dimension is stamped in its Comments with the pair of faces it spans. A rerun diffs the desired set against the stamped set. Rationale: a dimension between two references follows those references, so a wall that moves or resizes needs no intervention at all; rebuilding would discard manual position adjustments and recreate hundreds of elements for no gain. Rejected: stamp-and-rebuild, which was the earlier default for stand dimensions and is simpler but strictly worse here.

**Overlap avoided by sliding within the stretch.** A stretch has slack along its axis, so candidate positions are tried outward from its midpoint, and each candidate is accepted when its bounding box clears the boxes of dimensions already placed in the run. Greedy, order-dependent and cheap. Rejected: global layout optimisation (unnecessary), and accepting overlap (the user asked for none).

**Dimension type injected by name.** The graph looks the type up and fails loudly if it is missing. It never sets units, rounding or text size; Project Units and the type own those.

**Both directions in one pass, axis derived from wall orientation.** Aisle orientation comes from grouping faces by direction; nothing tells the graph which way aisles run.

## Risks / Trade-offs

- **A stand face mistyped as `Closed Wall - RX` loses its aisle silently.** Same failure as the tag change. -> Mitigation: the run reports every gap it skipped because one side was closed, so a mistyped face surfaces rather than vanishing.
- **A stand with no room, or a room that does not follow its walls, is classified wrongly.** A missing room makes both faces read as aisle-facing, so the stand is measured as an aisle on both sides. -> Mitigation: the run reports every face whose classification was decided by absence of a room over a stand wall, and counts rooms against stand walls.
- **References from ray hits may not be usable by `NewDimension`.** Resolved by the probe: 0 faces lacked a reference and two dimensions were created and read correctly.
- **The venue type may differ between models.** The test model had none; `RX - Generic Venue Wall` is the configured name. -> Mitigation: the type names are graph inputs, and the run fails loudly if a configured name matches nothing.
- **Non-orthogonal stands produce meaningless stretches.** -> Mitigation: detected and reported as skipped rather than dimensioned wrongly.
- **Crowded junctions may leave a stretch with no clear position.** -> Mitigation: placed at the midpoint and listed in the output; the count is the signal.
- **Ray count scales with open faces.** A 1000-stand hall is tens of thousands of rays. -> Mitigation: measure runtime in the scale task; rays are per face, not per sample, so this stays linear in stands.
- **Hundreds of dimensions slow the view.** -> Mitigation: one dimension per stretch, not per stand, and the separate dimension type lets the view filter or halve them.
- **A replaced wall invalidates its reference.** -> Mitigation: the key holds element ids, so a replaced wall reads as stale and the dimension is rebuilt.
- **Aisle dimensions compete with stand tags in the same space.** -> Mitigation: separate dimension type; the graph may optionally treat existing tags as obstacles.
