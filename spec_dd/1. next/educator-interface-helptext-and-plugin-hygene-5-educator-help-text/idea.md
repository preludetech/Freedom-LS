# Educator help text

Spec 5 of 5 in the Contextual help effort. Read the "Contextual help" section of
`spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on and may
run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

Educators see help on the educator interface buttons and areas most often misread. The first pass
covers:

- Staff table: "Staff member actions" header help (Add role, Deactivate staff member, Reactivate staff member) and "Role actions" header help (Deactivate role, Change cohorts).
- The "Other educator conversations" panel title area on the learner page.
- Learner Deactivate in the Account panel.
- Restart course in the learner Courses panel's actions column.
- Remove and Move in the cohort-row actions column, in the learner's Cohorts panel and in the cohort's Learners tab.

The help widget and its `help_text` option come from `educator-interface-helptext-and-plugin-hygene-1-help-widget`. This spec writes the help copy and wires it into the educator interface.

## Why

The inventory found buttons that sit close together and do different things: Deactivate role takes one role off a person, Deactivate staff member turns the person off in this organisation, and Remove on a learner's cohort row means something else again. Educators cannot tell them apart from the labels alone, and a column of header-less action buttons gives them nowhere to look.

## What is settled

- The first pass covers the five items in "What", and Change cohorts, Reactivate staff member and the two Remove and Move tables come with them.
- Restart course sits in a hand-written, header-less last column of the Courses panel. That column gets a visible header label so the help has a place to sit.
- Every header-less action column that gets help gains a visible header label. A screen-reader-only label is not enough.
- One header help explains all the buttons in its column and may show inert copies of those buttons.
- The staff table's card layout, where column headers are hidden, also shows the header help.
- The "Other educator conversations" panel is a `Panel`, not a data table, so its help goes in the panel title area.
- Learner Deactivate is a single button in the Account panel footer, so its help sits beside the button.
- Help is written to the `helptext-authoring` rules, in FLS words (`fls-dev:domain-glossary`) and the brand voice.
- Help never holds the only copy of a consequence. The confirm dialogs and hint text keep theirs.
- The `fls-dev:educator-interface` and `fls-dev:panel-framework` skills gain the placement rule: where help goes for a button, a column and a panel.
- The help widget's own work (the package feature, its docs, the panel-framework plugin placement rules) is not done here. This spec only uses it.

## Open until the spec

- Which of the other inventory candidates make the first pass: the Roles column (O1), the cohort Staff panel (O2), course registration tables (O5, O6), Status badges (O8, O9), audit log columns (O10), quiz results (O11) and the rest of O1 to O15. The spec picks, keeping visual noise low.
- The exact help copy for each item.

## Out of scope

- The learner interface.
- Animations, diagrams, a help centre and guided tours.
- Changing what any button does or what its confirm dialog says.

## Resources

- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_educator_help_inventory.md` (moves into this child)
- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/research_help_patterns.md`
- `spec_dd/1. next/educator-interface-helptext-and-plugin-hygene/design_brief.md`
- `claude_plugins/fls-dev/skills/educator-interface/SKILL.md`
- `claude_plugins/fls-dev/skills/domain-glossary/SKILL.md`
- Blocked by `educator-interface-helptext-and-plugin-hygene-1-help-widget`, `educator-interface-helptext-and-plugin-hygene-3-sdd-uses-domain-knowledge` and `educator-interface-helptext-and-plugin-hygene-4-helptext-authoring-plugin`.
- Collides with `educator-interface-staff-invitations-and-cohort-staff`: both edit the staff table and cohort Staff panel.
