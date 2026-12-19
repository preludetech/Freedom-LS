# Design brief: staff role screens

For the mockups `bugs-noticed-while-onboarding-1-staff-roles` needs, drawn with
`Skill(sdd:mockups)`. The owner approves them before the spec is planned. They should answer two
questions at a glance: what can this person do, and where?

## Sample data

One organisation, Your Brand, with eight cohorts. One staff member, Sam Lee: Question bank viewer and
Mark moderator on the organisation, Cohort admin on two cohorts, Cohort viewer on three.

## Screens and states

1. **Staff page.** Sam's row beside someone with no roles, an organisation admin and someone with one
   cohort. Show the long cohort list closed and opened. Wide and phone.
2. **Edit roles dialog.**
   - Sam's roles as they are now: organisation roles as checkboxes with descriptions, cohort roles as
     one row per cohort with an access choice and Remove.
   - Adding a cohort, with search.
   - A person with no roles.
   - An admin who may change only some of the roles, with the rest read-only.
   - Organisation admin ticked, and what the cohort list then says.
   - Phone width.
3. **Review step.** One role added, one cohort changed from viewer to admin, one cohort removed.
4. **Refusal.** The last organisation admin unticks Organisation admin.
5. **Add staff member.** The same role screen for a new account, with the name fields, and with
   nothing ticked.
6. **Cohort Staff panel.** A cohort admin, a cohort viewer and an organisation admin listed, and the
   edit dialog opened for that cohort alone.
7. **Staff quick view.** Sam's roles in full, with who added each and when.

## Constraints

- No radio buttons for roles.
- Where the access choice could be a select or a two-part switch, draw both on screen 2 for the owner
  to choose from.
- Use the panel framework's existing dialog, table and card shapes.
