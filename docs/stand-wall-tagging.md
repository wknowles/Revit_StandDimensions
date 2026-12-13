# Stand wall length labels

How to show each stand's drawn wall length on the exhibition plan. No Dynamo, no dimensions. A wall tag reads the wall's Length parameter, so the number follows the wall by itself.

**The rule:** tag only walls of type `Open Walls - RX`. `Closed Walls - RX` walls back onto a neighbouring stand and are never tagged, because a visitor never reads a length on them.

## Once per project

1. **Set the length format.** Manage ▸ Project Units ▸ Length ▸ Format: millimetres, 0 decimal places. The tag text uses this, and so do any dimensions in the file.
2. **Build the tag family.** File ▸ New ▸ Family ▸ `Generic Tag.rft`. Then Family Category and Parameters ▸ Wall Tags. Save as `Stand - Wall Length.rfa`.
3. **Add the label.** Create ▸ Label, click in the centre of the two reference planes. In Edit Label, add `Length` from the parameter list and set its unit format to mm, 0 decimals. Add a prefix such as `L=` if you want one. Click OK.
4. **Check the label list.** If `Length` is not in the parameter list on your build, stop — the shared-parameter fallback is a different setup. It is expected to be there.
5. **Load it.** Load into Project, and check the family appears in the wall tag list.

## Once per view

6. **Select the open walls.** Pick any `Open Walls - RX` wall, then Select All Instances ▸ Visible in View (right-click, or Modify ▸ Select panel).
7. **Isolate them.** With that selection active, use the view control bar's sunglasses icon ▸ Temporary Hide/Isolate ▸ Isolate Elements. Only open walls remain visible.
8. **Tag.** Annotate ▸ Tag ▸ **Tag All Not Tagged** — that is the ribbon button itself, not a submenu; in recent versions there is no separate plain `Tag All` to choose. In the dialog set the Walls row's tag to `Stand - Wall Length`, untick every other category, OK. If the row reads *No Tags Loaded*, the family is not loaded yet (step 5), and if it does not appear in the list at all, the family's category is not set to Wall Tags. Each wall gets one tag at its midpoint.
9. **Restore.** View control bar ▸ Temporary Hide/Isolate ▸ Reset Temporary Hide/Isolate.
10. **Repeat per view.** Annotations belong to one view, so every sheet view needs its own pass.

Do step 6 by isolating rather than by view filter: Tag All cannot filter by wall type, so the only way to keep closed walls untagged is to hide them while tagging.

## Islands: hide the spare tag, never delete it

A 3 × 6 island has four open walls, so it gets a 3, a 3, a 6 and a 6. To print one of each pair, select the redundant tag and use Hide in View ▸ Elements.

It must be **hidden, not deleted**. Deleting a tag leaves its wall untagged, so the next tagging pass puts a fresh tag back on that wall. A hidden tag still exists, so the wall stays tagged and the hidden state survives every later pass.

## Refreshing after model edits

Run Annotate ▸ Tag ▸ Tag All ▸ Tag All Not Tagged again. Walls that already carry a tag are skipped, edited walls keep their tag and show the new number, and new walls gain one.

Never use plain **Tag All**: it re-places tags on walls that already have them and discards any repositioning you did.

Changed lengths need nothing at all — the text is live.

## What the number is, and is not

- It is the wall's **length as drawn**, measured along its location line, which is what the tag reads.
- It is **not** the clear stand size. If the stand's walls sit outside its clear footprint, a 3 m stand labels as 3.1 m. Keep walls inside the stand outline if you want the two to agree.
- A wall run that spans two stands labels once, at the run's full length. Split the wall if you need per-stand numbers.
- A collinear run that happens to be split into segments gives one tag per segment.

## Belt and braces

Walk the aisles once and confirm every exposed stand face is typed `Open Walls - RX`. A face modelled as `Closed Walls - RX` is skipped by the tagging pass without any warning, and the stand quietly loses its label.
