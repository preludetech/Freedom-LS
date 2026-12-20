# Courses and course player

Spec 2 of 2 in the Bugs noticed while onboarding effort. Read the "Bugs noticed while onboarding"
section of `spec_dd/1. next/roadmap.md` first: it holds the build order, what this spec depends on
and may run beside, the decisions already taken and the assumptions every idea in the effort makes.

## What

1. **Courses page.** `/educator/organisations/<org>/courses` hides retired courses by default and can
   be searched by course name.
2. **Learner registrations.** The Registrations panel on a learner's Overview tab goes. The Courses
   tab takes over everything it did.
3. **Course player.** Moving between items changes only the parts of the page that differ, and the
   pressed control shows at once that it is working.

## Why

- Retired courses crowd the list, and a long list has no search.
- The Registrations panel looks like a copy of the Courses tab but has no way to register a learner.
  It is in fact the only place to deactivate or reactivate an individual registration and to see
  inactive ones. Nothing on the page says so.
- A learner who presses Next sees nothing happen until the next item arrives, and the wait grows with
  the course outline.

## What is settled

**Courses page**

- A Status filter works as the Learners page's does: it is always shown, and its default leaves out
  retired courses. Choosing Retired shows them, with the Retired badge they have today.
- Search matches the course title.

**Learner Courses tab**

- The tab lists inactive individual registrations as well as active ones and earlier runs.
- Each row holds every action that applies to that registration: Restart course, Deactivate,
  Reactivate, and the Extend deadline, Pause course and Resume course actions that
  `deadlines-6-educator-management` adds to the Registrations panel. Who may use each action, and
  when it is offered, does not change.
- Register for a course stays in the tab's header.
- A registration through a cohort has no Deactivate, as now.

**Course player**

- Outline links are ordinary links today and reload the whole document. They change the page the way
  Previous and Next do.
- Previous, Next and mark-complete already swap the content column through HTMX. They also replace
  the whole outline, and the server builds the full page for every step. The outline keeps its scroll
  position and its opened parts, and still shows the right current item, completion and progress.
- The pressed button shows a busy state at once and cannot be pressed twice. An outline link shows
  that it is loading too. Screen readers are told.
- A failed request clears the busy state, so the learner can try again.
- Back, Forward, bookmarks and the page with JavaScript off keep working.

## Open until the spec

- Where the time goes on a step through a course with a long outline: database queries, rendering the
  outline, or swapping it in the browser. Nobody has measured it. The spec measures it on a large
  course first, sets a target, and picks the fix from the result.
- Whether quiz page buttons and the reference pages get the same busy state in this spec.
- How a row with five or six actions is laid out on the Courses tab, wide and on a phone.

## Out of scope

- Changes to how deadlines, pauses or restarts behave.
- Search and filters on other educator tables.

## Resources

- `fls-dev:educator-interface`, whose Placement table and Learner Courses tab rules this spec changes.
- `fls-dev:learner-interface` for what belongs in the course player.
- `c-player-nav`, the one place the player's HTMX settings live, and `c-button`, which already has a
  `loading` state no player button uses.
