# Tasks

## 1. Tag family

- [ ] 1.1 Open a new Generic Tag family, set the category to Wall Tags, and verify the Save As offers `Stand - Wall Length.rfa`
- [ ] 1.2 Add a Label, open Edit Label, and verify `Length` appears in the parameter list; if it does not, stop and report before switching to a shared-parameter fallback
- [ ] 1.3 Configure the label as mm with zero decimals and load the family into the project; verify it loads without a warning and appears in Tag All's wall tag list

## 2. Runbook

- [x] 2.1 Write `docs/stand-wall-tagging.md` with the view workflow, the duplicate-tag rule and the rerun rule; verify each numbered step names the exact Revit command

## 3. First application

- [ ] 3.1 Tag a sample view containing at least one island stand and one row of clustered stands; verify the island shows one label per wall and the clustered stands show none on their shared closed walls
- [ ] 3.2 Verify the printed numbers match the walls' Length values in the wall's properties, in mm

## 4. Model audit

- [ ] 4.1 Check every aisle-facing stand wall is typed `Open Walls - RX`; verify by comparing the tagged walls against the aisle frontage in plan, so no exposed face is left unlabelled

## 5. Verification

- [ ] 5.1 Edit one tagged wall's length and verify the existing tag shows the new number with no command run
- [ ] 5.2 Hide the spare tag on an island, run Tag All Not Tagged again, and verify the hidden tag stays hidden and no duplicate appears
- [ ] 5.3 Add a wall, run Tag All Not Tagged, and verify only the new wall gains a tag

## Workflow follow-up

- Archive the change once the sample view and the audit pass.
