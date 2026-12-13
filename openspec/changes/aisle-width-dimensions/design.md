# Design

## Context

See proposal.md for motivation. Constraints that shape the approach:

- Aisles are empty space; only walls can be measured, so every decision here starts from wall faces.
- Two stand wall types, `Open Wall - RX` and `Closed Wall - RX`, plus `RX - Generic Venue Wall` at the hall boundary. The type combination is what separates an accessible aisle from the dead space inside a cluster.
- Stands carry their parameters on rooms; rooms are not needed for this and the run must not depend on them.
- 1000+ stands. Anything that scales with the number of faces per view has to survive that number.
- Dimensions are view-specific, and their formatting is owned by the dimension type, not by the code that creates them.
- No model is available from this repository, so the reference acquisition path is unverified until the probe task runs.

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

**Ray casting from open faces, using the hit reference.** For each `Open Wall - RX` face, shoot a ray from its midpoint along its outward normal; the first hit gives both the opposing face and the distance, and the hit carries the `Reference` a dimension needs. Pairing and reference acquisition in one operation, which is why this beats every alternative. Rejected: drawn centrelines (manual input the user rejected), distance-field sampling (gives widths but no references for dimensions), room-based measurement (aisles are not rooms).

**Segmentation by breakpoints, not by sampling.** Width can only change where a bounding face begins or ends, so the cut points are exactly the face endpoints, and every resulting interval has one width by construction. Deterministic, no sampling tolerance, no missed pinch between samples. Rejected: sampling widths along the aisle at fixed intervals and detecting changes, which needs a tolerance on a measurement that is exact.

**Merge and minimum thresholds as inputs.** Neighbouring stretches count as equal within 10 mm, and stretches under 500 mm are dropped. Both are graph inputs rather than constants, because the right values are a drawing decision.

**Reconcile by face-pair key instead of rebuilding.** Each created dimension is stamped in its Comments with the pair of faces it spans. A rerun diffs the desired set against the stamped set. Rationale: a dimension between two references follows those references, so a wall that moves or resizes needs no intervention at all; rebuilding would discard manual position adjustments and recreate hundreds of elements for no gain. Rejected: stamp-and-rebuild, which was the earlier default for stand dimensions and is simpler but strictly worse here.

**Overlap avoided by sliding within the stretch.** A stretch has slack along its axis, so candidate positions are tried outward from its midpoint, and each candidate is accepted when its bounding box clears the boxes of dimensions already placed in the run. Greedy, order-dependent and cheap. Rejected: global layout optimisation (unnecessary), and accepting overlap (the user asked for none).

**Dimension type injected by name.** The graph looks the type up and fails loudly if it is missing. It never sets units, rounding or text size; Project Units and the type own those.

**Both directions in one pass, axis derived from wall orientation.** Aisle orientation comes from grouping faces by direction; nothing tells the graph which way aisles run.

## Risks / Trade-offs

- **A stand face mistyped as `Closed Wall - RX` loses its aisle silently.** Same failure as the tag change. -> Mitigation: the run reports every open-to-closed gap it encountered, so a mistyped face surfaces as a one-sided gap rather than vanishing.
- **Joined or linked walls may not yield a usable `Reference` from a ray hit.** -> Mitigation: probe task runs before anything else; fallback is the nearest perpendicular face's reference, and a hard stop if neither works.
- **Non-orthogonal stands produce meaningless stretches.** -> Mitigation: detected and reported as skipped rather than dimensioned wrongly.
- **Crowded junctions may leave a stretch with no clear position.** -> Mitigation: placed at the midpoint and listed in the output; the count is the signal.
- **Ray count scales with open faces.** A 1000-stand hall is tens of thousands of rays. -> Mitigation: measure runtime in the scale task; rays are per face, not per sample, so this stays linear in stands.
- **Hundreds of dimensions slow the view.** -> Mitigation: one dimension per stretch, not per stand, and the separate dimension type lets the view filter or halve them.
- **A replaced wall invalidates its reference.** -> Mitigation: the key holds element ids, so a replaced wall reads as stale and the dimension is rebuilt.
- **Aisle dimensions compete with stand tags in the same space.** -> Mitigation: separate dimension type; the graph may optionally treat existing tags as obstacles.
