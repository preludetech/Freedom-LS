# Learner Tracking

_Last updated: 2026-12-21_

## Summary

- FLS records completion for every topic and form a learner works through, a progress percentage per course, and where to resume. This is the closest built-in equivalent to an activity log.
- Every quiz attempt is kept, with its answers (on a branching form, the answers on the learner's final path), score, pass/fail result, and whether the learner submitted, the [time limit](./learner-experience.md#quiz-time-limit) ran out, or a [disturbance rule](./learner-experience.md#presence-rule) ended it because the learner left.
- A learner's course can have several **runs**. When staff restart a course, the earlier run's progress, attempts and answers are kept, readable and unchangeable, and the learner starts a new run from zero. See [Course Runs](#course-runs).
- A learner's record shows each question as they were shown it, so later edits to a quiz do not rewrite their history.
- Educators see progress and quiz results for their cohorts in the [educator interface](./educator-interface.md) and can generate a [cohort report](./reports.md). Course progress and form records are read-only in the Django admin.
- **Not built:** time-on-task outside courses that set a minimum learning time, xAPI, and a CSV or API export of scores. See [roadmap](./roadmap.md).

## What Is Recorded

**Topics** — when the learner started, last opened and completed each topic.

**Quiz and form attempts** — each attempt is its own record, so the full history is kept. A quiz attempt holds the paper the learner was served, their answers, the score, the pass/fail result, and why it ended, including, when a disturbance rule ended it, how and when the learner left. An attempt is marked against the questions and question wording it served, so a quiz edited afterwards does not change an earlier score or what the record shows.

**Courses** — start, last-accessed and completion times, the progress percentage, and the item to resume from. Browsing a course without registering leaves no record.

**Learning time** — only for courses that set a [minimum learning time](./learner-experience.md#minimum-learning-time) on a topic, a part or a quiz. In those courses FLS records the active time each learner spends on each topic. Time on quizzes is not counted. Educators see it in the [educator interface](./educator-interface.md#the-learner-page), and it is read-only in the Django admin. It is not part of the [cohort report](./reports.md).

Progress belongs to the registration that granted access. A learner registered for the same course twice, for example through two organisations, has two independent sets of progress. See [multi-tenancy and isolation](./multi-tenancy-and-isolation.md#organisations). A restart gives the learner a new registration, so each run has its own progress.

Losing access never deletes progress. When a cohort or its course registration is deactivated, its members lose access through it, and their progress waits for them if access is restored.

## Progress Percentage

The percentage is completed items divided by total items in the course. A topic or survey counts once the learner completes it. A quiz counts only once the learner's latest attempt passes, unless it has no pass mark. A topic or quiz placed twice in a course counts as two items.

## Course Runs

A **run** is one learner's pass through one course. Most learners have one. When staff restart a course for a learner, a new run begins and the learner starts again from zero: nothing from the earlier run counts towards it, so they complete every item and pass every assessment again. Only that learner restarts. If the course came through a cohort, the cohort and its other learners are unchanged.

The earlier run is kept for the record. Its topic completion, quiz attempts, answers, scores and progress percentage stay readable and cannot be changed, except that a mark moderator can still moderate a mark on one of its attempts, which supports record-retention requirements. A quiz sitting still open when the course is restarted is closed with the reason "Course restarted".

Earlier runs are left out of the current run's progress, deadlines, course access and reporting. Deadline settings carry to the new run as a snapshot taken at the restart, so later changes to the cohort's deadline settings do not reach a learner restarted from it, and the deadline clock starts again. A learner's own deadline overrides, pauses and extensions stay with the earlier run.

Staff restart a course from the learner's page in the [educator interface](./educator-interface.md#the-learner-page), with a required reason that is kept in the audit log, and a restart cannot be undone. Not built: a learner-facing view of earlier runs, a limit on the number of restarts, automatic restarts (a [quiz attempt limit](./learner-experience.md#quiz-attempt-limits) only locks the quiz), and deleting an earlier run.

## Who Can Read Tracking Data

- **Administrators** — read-only access in the Django admin to course progress, form attempts and answers to forms other than quizzes. See [admin interface](./admin-interface.md#learner-progress).
- **Educators** — completion and progress for the cohorts and learners they can reach, each learner's quiz attempts and scores, their automatic exits under a [presence rule](./learner-experience.md#presence-rule), and the cohort report. Reading a learner's answers needs the question bank viewer role. See [educator interface](./educator-interface.md#access-control).
- **Learners** — their own progress, in the course player and on their dashboard. There is no data export for learners.

## Limits

- **No time-on-task in other courses.** Courses that set no minimum learning time record start and completion times, not time spent.
- **Stimulus text is not versioned.** Question wording is kept as the learner saw it; other form text is not.
- **No structured score export.** The [cohort report](./reports.md) is a document for reading and filing; integrating scores elsewhere needs a custom integration.
- **No xAPI.** See [roadmap](./roadmap.md).
- **Legal consent** is tracked separately; see [authentication](./authentication.md).
