# Answers: deadlines-5-reminders

Asked by `/sdd:spec_from_idea` after the research landed and before the spec was written.

- Q: Where do the "approaching" offsets live, and what are the defaults? → A: A list of whole days on the deadline policy, settable at every layer, default 7 and 1 days before, capped at 4 entries. An empty list means no approaching reminders.
- Q: How do several deadlines falling together read to a learner? → A: One notification per learner, course, category and due date. It names the item when there is one and gives a count when there are several.
- Q: Who gets the educator notification, and what does one row cover? → A: One row per educator per cohort and course (target `CohortCourseRegistration`), with the count recomputed each run, sent to that cohort's own cohort-level educators only. Learners on an individual registration raise one row per course to organisation- and site-level educators.
- Q: What happens to deadlines that were already missed when the sweep first sees them? → A: No cutoff. No deadlines are in play in production, so there is no first-run flood to guard against. Add no cutoff setting. Every missed deadline on an incomplete current run notifies and fires `deadline.missed`.
- Q: Does `mark_overdue` off change anything? → A: It suppresses only the learner's missed-deadline notification. Approaching and due-today reminders, the educator notification and `deadline.missed` still happen.
