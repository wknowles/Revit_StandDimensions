# Design

## Context

See proposal.md for motivation. Constraints that shape the approach:

- Revit 2027, stand walls modelled as walls with a Room inside each stand carrying the stand parameters. Rooms are not needed for labelling; the wall type is the whole discriminator.
- Two stand wall types: `Open Walls - RX` for faces a visitor can reach, `Closed Walls - RX` for faces backing onto a neighbouring stand.
- The drawing is an exhibition plan set out per view; annotations are view-specific.
- No access to the model from this repository, so nothing here can be tested outside Revit.

## Goals / Non-Goals

**Goals:**
- A length readout that is correct, self-maintaining, and placed without manual drafting per wall.
- A rule that is one command per view to apply and to refresh.

**Non-Goals:**
- Measuring clear stand size between wall faces. That number needs a dimension between two elements, which a tag cannot do.
- Splitting a single wall run that spans several stands into per-stand lengths. Length is per wall element.
- Any Dynamo, API or add-in deliverable.

## Decisions

**Tags instead of dimensions.** A wall tag reads the wall's `Length` built-in parameter, sits at the wall midpoint, and updates its text when the wall changes. Dimensions would need a graph to find references, dedupe parallel pairs, keep lines outside the footprint, and delete and rebuild on every rerun. Tags remove all four problems. Rejected: auto-dimensioning via Dynamo (much more machinery for the same number), a wall schedule (correct but off-sheet), model text (dead text that must be redone by hand).

**Built-in Length in the label, no shared parameter.** Autodesk's wall-tag documentation lists Length as an instance parameter a wall tag can report, so the label binds to it directly. A shared parameter plus a Dynamo push would only be needed if the Length entry does not appear in the Edit Label list on this Revit build; that is checked first in the runbook.

**The wall type is the filter, and it is applied by isolation at tag time.** Tag All cannot filter by wall type, so the view is temporarily reduced to `Open Walls - RX` (Select All Instances > Visible in View > Isolate Elements), tagged, then restored. Rejected: a permanent view filter that hides `Closed Walls - RX`, which works but forces a second view whenever closed walls must print.

**Tag All Not Tagged, never Tag All.** The former adds labels to untagged walls and leaves existing ones alone, which is what makes refresh cheap. Plain Tag All re-places labels and would move work the user has already positioned.

**Hide the spare island tag, don't delete it.** Deleting a tag leaves its wall untagged, so the next tagging pass puts it back. A hidden tag still exists as an element, so the wall stays tagged and the hidden state persists across passes. Rejected: accepting four labels per island (the user's fallback, but noisier), a Dynamo pass that deletes by rule (new machinery for two clicks per island).

## Risks / Trade-offs

- **Length is the location-line length, not the clear stand size.** Accepted explicitly: a 3 m clear stand whose walls sit outside its outline labels 3.1 m. → Mitigation: fix the modelling convention (walls inside the stand outline) rather than the label.
- **A closed wall facing an aisle loses its label silently.** If a stand's exposed face was modelled as `Closed Walls - RX`, the tag pass simply skips it and nobody notices. → Mitigation: the audit task in tasks.md checks that every aisle-facing stand wall is `Open Walls - RX`.
- **Rounding is project-wide.** Tag text follows Project Units > Length, so it cannot round differently from dimensions. → Mitigation: set Length to mm, 0 decimals once.
- **A wall run split into collinear segments yields several labels, a long single run yields one.** Accept as drawn.
- **Tags land horizontally even on vertical walls.** Position is centred; rotation is not. Accept; it reads correctly on a plan.
- **Tags on elements inside a linked model may not be supported by this Revit build.** → Mitigation: confirm stand walls are in the host model, not a link.
