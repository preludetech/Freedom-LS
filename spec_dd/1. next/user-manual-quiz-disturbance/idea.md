The quiz `disturbance` setting (`auto_fail` / `auto_mark`) has no page in the user manual. An author cannot learn from the manual how to set it, a learner's page does not say what happens when they leave such a quiz, and an educator has no page that walks through reading a disturbed attempt. `reference/about-quiz-attempt-records.md` now lists the completion reasons and what a disturbance records, but nothing shows the flow end to end.

## What is known

- The setting is described in `docs/product/content-editing-workflow.md` (Quiz disturbance) and `docs/product/learner-experience.md` (presence rule). It applies only to a QUIZ under a presence rule; `auto_fail` needs a pass mark above 0; `submit_on_exit` under a presence rule behaves as `auto_mark`.
- The learner leaves by signing out, by an automatic exit, or by staying away past the timeout. The attempt ends even if they never come back. A returning learner lands on the results page, which says how and when the attempt ended; an auto-failed result does not list the incorrect answers.
- The educator's attempt Summary shows **Completion reason**, **Triggered by** and **Disturbed at**; an auto-failed attempt's paper carries the note "Failed because of a disturbance. These marks are not counted."
- Seed: `uv run python manage.py qa_create_disturbance_quizzes` makes a course with an Auto-mark quiz, an Alias quiz (`submit_on_exit`) and a Limited auto-fail quiz under a presence-timed part.

## Proposed direction

Add a `quiz-disturbance` flow to `.claude/user-docs/flows.md` (Topic: Presence and inactivity) and run `/user-docs:document_flow` on it:

1. author -> an author page on setting `disturbance` on a quiz, linked from `author/set-an-inactivity-rule.md`.
2. learner -> a learner page on what happens when they leave such a quiz, linked from `learner/stay-active-on-a-timed-page.md`.
3. educator -> reading a disturbed attempt, as a section of `educator/review-a-quiz-attempt.md` or its own page.

Concept: `reference/about-quiz-attempt-records.md`.

## Out of scope

- Any change to how disturbance behaves.
