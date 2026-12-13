# Spec Delta

## Purpose

Defines how stand wall lengths appear on exhibition floor plans: which walls carry a length label, what the printed number represents, and how labels behave when the model or the tagging pass changes.

## ADDED Requirements

### Requirement: Only accessible stand walls are labelled

A stand wall SHALL carry a length label if and only if its wall type is `Open Walls - RX`. Walls of type `Closed Walls - RX` SHALL carry none.

#### Scenario: Open wall is labelled

- **WHEN** a view is tagged and a stand wall has type `Open Walls - RX`
- **THEN** the wall carries exactly one length tag, positioned at the wall's midpoint

#### Scenario: Closed wall is not labelled

- **WHEN** a view is tagged and a stand wall has type `Closed Walls - RX`
- **THEN** no length tag is placed on that wall

### Requirement: The label reports the drawn wall length

The label value SHALL be the wall's built-in Length parameter, formatted in millimetres with zero decimals, with no leader.

#### Scenario: Wall length changes

- **WHEN** a labelled wall's length is edited
- **THEN** the existing tag shows the new length without any command being run

#### Scenario: Wall is drawn outside the stand outline

- **WHEN** a stand's walls sit outside its clear footprint
- **THEN** the label reports the drawn wall length, not the clear stand size

### Requirement: Redundant island labels are hidden, not deleted

Where opposite walls of an island stand carry the same length, the spare tag SHALL be hidden in the view rather than deleted, so the label rule stays satisfied.

#### Scenario: Duplicate is hidden

- **WHEN** the spare tag on an island stand is hidden in the view
- **THEN** the wall remains tagged, so a later tagging pass does not place a new tag there

#### Scenario: Duplicate is deleted instead

- **WHEN** the spare tag is deleted rather than hidden
- **THEN** the wall counts as untagged and the next Tag All Not Tagged places a replacement tag

### Requirement: Repeated tagging is safe

Re-tagging a view SHALL add labels only for walls that have none, leaving existing labels in place.

#### Scenario: New wall added after tagging

- **WHEN** Tag All Not Tagged runs on a previously tagged view after a wall was added
- **THEN** the new wall gains a tag and existing tags keep their position and text

#### Scenario: View tagged twice

- **WHEN** Tag All Not Tagged runs twice on an unchanged view
- **THEN** no wall carries a second tag
