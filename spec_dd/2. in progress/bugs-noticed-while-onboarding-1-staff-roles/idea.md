# Staff roles

Spec 1 of 2 in the Bugs noticed while onboarding effort. Read the "Bugs noticed while onboarding"
section of `spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on
and may run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

One Edit roles dialog shows every role a staff member holds in the organisation and changes them in
one save. It replaces four dialogs: Add role, Change role, Change cohorts and Deactivate role. Add
staff member uses the same role screen. The Staff page, the staff quick view and a cohort's Staff
panel show cohort roles clearly, cohort by cohort.

## Why

A person can hold several roles at once, but Add staff member offers them as radio buttons, so an
admin gives one and then comes back for each of the others. Change role is a radio too, and it only
swaps one cohort role for the other. The Staff table names two cohorts per role and then "+2 more",
with the full list only in a tooltip.

## What is settled

**The role screen**

- Organisation roles are checkboxes, each with its name and description. Any number can be ticked,
  including none.
- Cohort roles are a list with one row per cohort. Each row has the cohort's name, one access choice
  (Cohort viewer or Cohort admin) and Remove. An Add cohort control adds a row.
- The access choice is not a radio group.
- Nobody is given both cohort roles on one cohort, because Cohort admin includes everything Cohort
  viewer permits. Someone who already holds both shows as Cohort admin, and saving any change to
  that row leaves one role.
- Ticking nothing is valid when adding a staff member. They join the staff with no roles.

**Saving**

- A review step lists what will be added and what will be deactivated before anything is written.
- Either every change is saved or none is.
- Each role given or deactivated writes its own audit log entry, with the actions used today.
- When a save deactivates a role, the review step takes a reason, as Deactivate role does today.

**Who can change what**

- The permission rules stay as they are. An admin gives only roles at or below their own, inside
  their own scope. The last organisation admin cannot be removed.
- Roles the viewer may see but not change show as read-only. Roles they may not see stay hidden, and
  saving leaves both untouched.
- On a cohort's Staff panel, the edit control opens the dialog for that cohort only. Remove from
  cohort stays as its own button.
- Deactivate staff member and Reactivate staff member stay as they are.

**Showing cohort roles**

- The Staff page and the staff quick view name the access beside each cohort, as in "Cohort A, Cohort
  admin". A long list can be opened in full without a tooltip.

**Mockups first**

- The owner found earlier designs of these screens poor. The spec draws mockups to `design_brief.md`,
  and the owner approves them before the plan is written.

## Open until the spec

- Which control the access choice uses: a select, or a two-part switch.
- How the screen explains that one organisation role includes another. Organisation staff and roles
  viewer includes Organisation staff viewer, and Organisation admin already reaches every cohort.
- How a person with many cohorts is shown on the Staff table and on a phone.
- How the dialog works with JavaScript off, as the current ones do.

## Out of scope

- New roles, and changes to what a role permits.
- Pending invitations and the cohort Staff tab: `educator-interface-staff-invitations-and-cohort-staff`.
- Help icons on roles: `educator-interface-helptext-and-plugin-hygene-5-educator-help-text`.

## Resources

- `spec_dd/1. next/bugs-noticed-while-onboarding/design_brief.md`: every screen and state to draw.
- `spec_dd/3. done/2026-11-13_08:06_educator-interface-13-staff-roles/`: the spec that built the
  current dialogs, with `research_ux_patterns.md` on how other systems show scoped roles.
- `fls-dev:educator-interface`, whose Staff roles and Placement rules this spec changes.
