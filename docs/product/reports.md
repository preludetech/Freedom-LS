# Cohort Reports

_Last updated: 2026-12-18_

## Summary

- FLS generates a single A4 PDF progress report for a cohort, covering every course that cohort is registered for — including courses whose registration has since been deactivated, which are included and marked rather than dropped.
- The report holds a cover, a cohort-at-a-glance page, a contents and definitions page, a landscape summary table per course, and a detail section per learner. Quiz scores follow any [mark moderation](./educator-interface.md), with the system's own result shown alongside, and a moderation record lists every current change. Beyond that record it carries no question-level detail; the cohort's quiz confusions are on screen only.
- Four at-risk rules — no recorded activity, a failed latest quiz attempt (a sitting ended by a course restart doesn't count), inactivity beyond a threshold, and no attempts left at a quiz — flag learners identically on the at-a-glance page and in their own section.
- The same report is shown on screen in the cohort's Report tab in the [educator interface](./educator-interface.md#reporting). The PDF is generated on demand from that tab or the Django admin and runs in the background; the finished PDF is downloaded through a permission-checked link, never a public media URL.
- The report leads with the **organisation's** own name and logo; the platform appears only as a small "Powered by" mark naming the site, which cannot be switched off.
- **Not built:** scheduled or emailed reports, retention or expiry of stored PDFs, and any per-learner or publicly shareable link. See [Limits](#limits).

## What the Report Is

One portrait A4 PDF per cohort, covering every course that cohort is registered for, a section apiece. A course whose registration has since been deactivated still appears and is marked inactive — learners did that work and it should not vanish from the record.

The audience is internal educators and staff, so the report uses learners' real names and is not anonymised. It exists to be taken into a meeting, filed, marked up, or handed to someone who does not have a login.

![](screenshots/cohort_report_cover.png)

## What Is In It

**Cover** — leads with the organisation's own logo and name as the primary brand, or its name alone set as a wordmark where no logo has been uploaded. Then the cohort, the courses covered with inactive registrations marked, and when the report was generated and by whom. The platform appears only as a small "Powered by" mark naming the site, on the cover and again in every interior page footer — and not at all for a cohort in the site's own default organisation, where the platform already is the brand. The cover states plainly that both the figures and the cohort's membership are a snapshot taken at generation time.

**Cohort at a glance** — headline numbers (cohort size, median completion, how many have not started, meaning nothing at all is recorded for them, how many have completed everything) and a "learners needing attention" list drawn from the at-risk rules, worst-first, each pointing at that learner's own page. The list is capped, and the cap is disclosed — "18 learners flagged, 12 shown" — rather than silently truncated.

**Contents and definitions** — a table of contents with real page numbers and PDF bookmarks, followed by a plain-language methodology block: what "complete" means, that a quiz score is the latest attempt, what counts as an attempt, that multi-select quiz scoring changed so a score stored before that change can disagree with how the same answer would score now, and what is excluded.

**Summary of learner progress** — one landscape table per course, listing each learner's completion percentage and count, the last item they completed and when, and a column per quiz carrying their latest score and attempt count. Header rows repeat on every page a table spans. A course with more quizzes than fit across an A4 landscape page splits into continued tables rather than shrinking the type to illegibility; the column budget is configurable, since it depends on the page size and typeface a deployment uses.

![](screenshots/cohort_report_summary_table.png)

**Details per learner** — one section per learner, alphabetical by surname, starting on a fresh page and carrying their name in the running header. It shows every at-risk flag they tripped, every item they completed and when, and every quiz attempt with its score and whether the learner submitted it, [time ran out](./learner-experience.md#quiz-time-limit), or a [disturbance rule](./learner-experience.md#presence-rule) ended it, with how the learner left and when. The PDF does not list which questions or options a learner got wrong. A learner with nothing recorded gets an explicit "No activity recorded" line, and a learner with no flags is told so — silent omission reads as a data bug.

**Moderation record** — where a mark moderator has changed a quiz mark, the report, on screen and in the PDF, uses the moderated mark and shows the system's own result beside it. The PDF then adds a moderation record listing each current change: the learner, quiz, attempt and question, the system's and the moderated mark, who changed it, when, and why. A cohort with no moderated mark has no such section.

## At-Risk Flags

Four rules run against every learner: **no recorded activity at all**, **failed their latest quiz attempt** (a quiz with no pass mark yields no verdict, so it cannot trigger this), **inactive for a number of days** since their last completion, a quiz sitting counting whatever its verdict, unless they have finished everything, and **no attempts left** at a [quiz with an attempt limit](./learner-experience.md#quiz-attempt-limits) they have not passed, naming the quiz. A learner can trip several and shows every reason.

Both the at-a-glance attention list and the learner's own section render from one evaluation, so a name spotted on the front page shows identical flags when you turn to their page.

The rules are a fixed list in code. There is no setting to add, remove, or retune one — a downstream project that needs a different rule or a different inactivity threshold has to fork until rule selection moves into the database. See [configuration and extension](./configuration-and-extension.md) and the [roadmap](./roadmap.md).

## Quiz Confusions

The Report tab's quiz confusions ask, cohort-wide, which questions people got wrong — using each learner's **first** completed attempt only. An attempt a [disturbance rule](./learner-experience.md#presence-rule) failed is left out, since its marks are not counted. A question whose mark a moderator changed counts as moderated. Retakes let a learner remember an answer they have already seen, which would make a genuinely hard question look easy.

Questions are ranked worst-first and the list is capped per quiz with the cap disclosed ("showing worst 10 of 23 questions with at least one incorrect answer"). The correct option is always shown beside the incorrect ones the question attracted, so a table stands on its own without turning back to the course. Below a small-group threshold the report gives a plain count — "7 of 9 learners got this wrong" — rather than a percentage, which would imply a precision that is not there. The analysis carries a standing caution that a high error rate can mean a hard-but-fair question rather than a broken one.

Free-text questions have no notion of a correct answer in FLS and are excluded from this analysis entirely.

**This analysis is on screen only.** The PDF contains no quiz confusions and no per-learner wrong answers. On screen, the confusions need the Question bank viewer role in the cohort's organisation (see [Staff and roles](./educator-interface.md#staff-and-roles)). A staff member without it sees a note in their place, and the rest of the Report tab is unchanged. Each time a holder of the role is shown the confusions, it is recorded in the audit log; see [security and data handling](./security-and-data-handling.md).

## Generating and Downloading

A report is requested from the cohort's Report tab in the educator interface, or from the Django admin, by a staff member whose role covers the target cohort — any of the [educator roles](./educator-interface.md#access-control), on a cohort it reaches. Generation runs in the background rather than making the requester wait, and the report list shows how far along it is. Only one report can be in flight for a cohort at a time, so a second request while one is running does not start a duplicate. A failed generation surfaces its error in the list and the cohort can be retried straight away. A report whose generation was interrupted, by a restart or a crash partway through rendering, is closed as failed by a scheduled sweep rather than being left in flight forever, so the cohort is not blocked from asking again. See [deployment](./deployment.md) for that sweep. The downloaded file is named for the organisation and cohort, and the PDF's own document properties name the organisation as author and the site as generator, so a copy passed on to a learner, employer or funder identifies itself as that organisation's record.

The Report tab also shows the report's figures on screen, so an educator can check a cohort without generating a PDF. Those figures are recalculated every few minutes, so they can lag very recent progress; a PDF is always built from current data. See the [educator interface](./educator-interface.md#reporting).

See [admin interface](./admin-interface.md#cohort-progress-reports) for the admin flow, and [security and data handling](./security-and-data-handling.md) for the access and privacy posture — a generated report holds learner names and scores, but no individual answers, and is served through a permission-checked download rather than a media URL. Requesting a report and downloading one, from the educator interface or the Django admin, are each recorded in the organisation's [Audit log](./educator-interface.md#audit-log), so an administrator can see who asked for a report and who downloaded it, and when.

## Limits

**No scheduled or emailed reports.** Generation is manual, one cohort at a time, from the Report tab or the admin. There is no recurring schedule and no email delivery.

**No retention or expiry.** A generated PDF is kept until an administrator deletes it by hand.

**No shareable link.** A report is reachable only by an authorised staff member, through the educator interface or the admin. There is no link that can be given to a learner or an external party.

**The platform attribution cannot be switched off.** A report carries a small "Powered by" mark naming the site on its cover and in every footer, alongside the organisation's own brand, with no setting to remove it. See [roadmap](./roadmap.md).

**Activities and free-text answers are excluded** from completion figures and from the quiz analyses, because FLS records no completion data for activities and no correctness concept for free-text answers.

**Retired content stays in the report but not in completion.** A topic, quiz, question or option removed from the course source (see [retiring removed content](./content-editing-workflow.md#retiring-removed-content)) keeps the progress and answers learners recorded on it and is marked as retired, but no longer counts toward a learner's completion percentage. A course that is itself retired keeps its section, marked as retired, and reports each learner's progress as it stood on the date it was retired, which the section states.

**Reports follow the current question, not the version a learner saw.** A report counts answers against the question as it reads now, so after a question is revised partway through a cohort's run, one row can mix answers given to the earlier and the revised wording. See [learner tracking](./learner-tracking.md) for how question versions are recorded.

**Individually registered courses are not covered.** Only the cohort's own course registrations appear; a course a learner joined on their own is absent from the report. Within a covered course, the completion figures, quiz attempts and at-risk flags reflect only the work done under the cohort's own registration — the same learner's activity through a registration of their own, or through another organisation, is not folded in. A learner restarted out of the cohort's run stays in the report, marked as a staff restart, and is reported on their new run only; their earlier run's progress, quiz scores and first attempts are left out. See [course runs](./learner-tracking.md#course-runs).

**Deadlines are not shown.** Deadlines are a live-tracking concept and a point-in-time PDF is deliberately not where they belong.

**The report is a snapshot.** Figures and cohort membership reflect the moment of generation. Cohort membership carries no history, so a learner removed from the cohort does not appear in a later report, as though they were never in it.

## See Also

- [Deployment](./deployment.md) — the system libraries and background worker report rendering needs.
- [Configuration and extension](./configuration-and-extension.md) — the settings governing report storage, size caps, and typography.
- [Learner tracking](./learner-tracking.md) — what the underlying progress data records and what the completion percentage means.
