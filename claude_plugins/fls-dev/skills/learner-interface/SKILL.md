---
name: learner-interface
description: "Where things sit in the FreedomLS learner interface: what the course detail page may hold, and which controls belong in the course player. Use when writing an idea, spec or plan that gives learners a new control or state, when adding or moving a learner page or control, when capturing feedback on a learner page, when QA judges a demo course, and before writing an idea, spec or plan that edits `demo_content/`."
allowed-tools: Read, Grep, Glob
---

# Learner interface

`freedom_ls/learner_interface` serves the learner's pages: the dashboard, the course listing, the
course detail page and the course player. This skill says which page holds what.

## Course detail is a details page

The course detail page (`course_detail.html`) describes the course and offers one way in.

- It holds the course's details (hero, stats, outline, what the course includes) and its CTA:
  enrol, apply or express interest for a visitor; Start, Continue or Review for a registered
  learner.
- A registered learner always gets a CTA into the player, whatever state their run is in (paused
  included). Only ended access takes the CTA away.
- A state the learner's run is in shows as one plain line under the CTA at most: no callout, no
  button, no form.
- The outline lists the course's contents: each row is a number, a type icon and a title. A chip,
  label or date about the learner (Paused, In progress, a deadline) shows in the player's outline
  only. A chip added to the shared outline partial (`course_minimal_toc.html`) sits behind
  `hide_status_chips`, which course detail sets.
- Course detail changes only when the user asks for a change to course detail by name. A spec or
  plan that adds a status, label or control to the outline or another shared partial names the
  player as the place it shows and leaves course detail as it is.
- A spec that adds a learner control places it in the course player, never on course detail.

## The course player holds every control over a run

A control that acts on the learner's run of a course lives in the course player
(`_course_base.html` and the pages that extend it): pause, resume, restart, per-course settings,
and any control a later spec adds.

- A control that is not about the current item sits at the bottom of the outline panel, after the
  reference and revision entries, as a low-emphasis link. Its form opens as a player page in the
  content panel, with the outline beside it.
- A state that stops the learner working (paused, closed) replaces the item in the content panel
  with a notice that names the state, its dates, who caused it when it was not the learner, and
  the control that ends it when the learner may end it.
- While such a state holds, every player route leads to the course home that shows it, reference
  pages included. None of them sends the learner to course detail.
- The player offers and accepts a run control only from a learner who can open the course's
  content, or whose run is in the state that control ends. Anyone else goes to course detail, as
  on every other player page.

## Every move shows busy, and a step sends only what changed

- Every control that moves the learner shows the busy state from press to arrival, and a second
  press sends nothing. This covers item, reference and exam runner navigation, outline links and the
  footer buttons of the player pages. A new one follows `cotton/player-nav.html`. A busy control is
  never `disabled`, which would drop a submitter from the posted data. The course finish, revision,
  pause and resume controls and the closed-item page's body buttons have no busy state yet.
- A player step (one item to another of the same course, through `view_course_item`) swaps only two
  outline rows, the one left and the one reached, with their part headers and the outline's non-row
  pieces. So a new non-row piece of the outline that a step can change is also sent out of band in
  `_course_base.html`, and a change to any other row shows at the next full load.
- Everything else gets the full page: reference pages, results, paused and other player views, a
  non-HTMX request, a history restore, and a page whose course record or outline mode has changed
  since it rendered. Course detail's outline links are plain full-page links.

## Demo content demonstrates functionality

The courses in `demo_content/` show how FLS features and content widgets work. They are not real
coursework and nobody learns from them, so their titles and text do not matter.

- A demo course changes only to demonstrate a feature or widget. Its title and text stay as they
  are: no rewrite to match a title, to read more realistically, or to suit a manual screenshot.
- Demo content is exempt from the realistic-data rules that bind seeds and the user manual. The
  manual shows only courses the flow seeds build, never a demo course.
- QA checks that each widget on a demo course renders and works: the video plays, the image loads,
  the quiz scores.
- QA does not check whether a video, image or diagram matches the text around it, or whether the
  course material is correct. A mismatch there is not a bug.

## Visual checklist

What QA checks in a screenshot of a learner page.

- A demo-content widget (video, picture, diagram, quiz) renders and works; whether it matches its
  surrounding text is not checked.

- Course detail shows the course's details, one CTA and at most one plain status line: no link,
  button or form that changes the learner's run.
- A course detail outline row shows a number, an icon and a title: no chip (Paused, In progress),
  no label, no date.
- A control over the learner's run (pause, resume and the like) appears only in the course player.
- A pressed player or exam runner button shows a spinner and "Loading...". A pressed outline link or
  page dot dims.
- After a player step the outline keeps its scroll position and opened parts, and marks only the new
  item as current.
