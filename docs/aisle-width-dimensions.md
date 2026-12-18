# Aisle width dimensions

One Dynamo run dimensions every aisle between stands in the active plan view. No drawing, no selection, no picking.

## What you need first

1. **A dimension type named `Aisle Widths`.** Duplicate any dimension type, rename it, and set its text, ticks and arrow style. Its formatting and Project Units are what the dimensions print in; the script never sets units. If the type is missing the script stops with a message telling you to create it. The type is reserved for the script: every dimension of that type in the view is managed by a rerun.
2. A plan view active in Revit showing the stands.
3. The script: `dynamo/aisle_dimensions.py`, pasted whole into one Dynamo **Python Script** node.

## Run it

With the plan view active, drop the node, paste the script, Run. Optional inputs on `IN` override the top-of-file settings; leave them unwired for defaults.

| setting | default | meaning |
|---|---|---|
| `DIMENSION_TYPE_NAME` | `Aisle Widths` | dimension type to use, looked up by name |
| `MERGE_TOL_MM` | `10` | widths closer than this merge into one stretch |
| `MIN_STRETCH_MM` | `500` | stretches shorter than this are not dimensioned |
| `SLIDE_STEP_MM` | `250` | step used to slide a dimension clear of an overlap |
| `PROBE_MM` | `50` | how far outside a wall face the room test samples |
| `STAMP_PREFIX` | `AISLE_DIM` | prefix of the Comments stamp on created dimensions |
| `DRY_RUN` | `False` | set `True` to get the report without changing the model |

## What counts as an aisle

- Only gaps between two `Open Wall - RX` walls that face each other across empty space with overlapping spans, and with nothing standing in the rectangle between them.
- A side of an `Open Wall - RX` wall belongs to an aisle only if the space outside it is in no room. The room boundary loops decide this: inside a room is the stand's side, outside every room is circulation. That is what excludes the inside of a stand, including an island stand whose walls are all open.
- Gaps against a venue wall are **not** dimensioned, and neither is the inside of a stand or the space behind closed walls.
- A junction where a bounding wall is missing splits the corridor into two stretches, and each gets its own dimension.

## Where the dimensions go

- One dimension per constant-width stretch, drawn between the two walls' **centre lines**, so its value is centre to centre, not face to face.
- The dimension starts at the middle of the stretch. If its bounding box would overlap a dimension already placed, it slides along the stretch in `SLIDE_STEP_MM` steps until it clears. If no clear position exists it stays at the midpoint and the report says so.
- Nothing else in the view is touched.

## Rerunning

Run it again after the layout changes. The script owns the `Aisle Widths` dimension type in the view: it recognises its dimensions by their type and by the two walls each one references (`Dimension.References`). Do not use that type for dimensions you place yourself — the script treats every dimension of that type as its own and deletes any that do not match a stretch.

- **Kept** — a dimension of the type whose two referenced walls match a stretch: left exactly where it is, including any nudges you made; it updates its own value if a wall moves.
- **Created** — a stretch with no matching dimension.
- **Deleted** — a dimension of the type that no longer matches any stretch (its wall was removed or rebuilt).

Revit 2027 exposes no Comments or Mark parameter on dimensions, so the type and the references are the marker. The report line `Existing Aisle Widths dimensions in view: N -> keep K, delete S, create M` is the check: on an unchanged model, keep should equal N, delete and create zero.

## Reading the report

- `Stretches: N kept` — the stretch list is what gets one dimension each: axis, width, span and walls.
- `Aisle-facing Open sides with no opposite partner` — walls whose outside faces an open span wider than any stand-stand gap (usually toward the venue) or a junction. If one you expect to be an aisle appears here, its opposite wall is probably mistyped or missing.
- `Open walls with both sides aisle-facing` — a stand with no room (or a room that does not touch its walls). Check those stands.

## Limits

- Walls must be axis-aligned (horizontal or vertical). Others are listed and skipped.
- A wall is classified by its midpoint, so a wall bordering two different stands with different sides is assumed uniform.
- Room boundaries must follow the stands; a missing room makes a stand's inside look like circulation.
- Overlap avoidance is best-effort: the report lists any stretch with no clear position.
