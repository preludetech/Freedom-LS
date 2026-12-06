# Reference implementations: staff view of used/remaining attempts and lockouts

Scope: the staff-facing side. The setting and enforcement side is in `spec_dd/3. done/2026-12-02_07:31_sacaa-compliance-assessment-controls-2-attempt-limits/research_reference_implementations.md` and is not repeated. Bar for this file: only what I read is stated as fact; the rest is marked unconfirmed.

## Headline finding

I found no reference LMS that shows staff a per-learner "attempts used / left" plus "next attempt opens at" in one place, or that flags locked-out learners in a list. The references give staff two things instead: a per-learner attempts list (to review) and a per-learner action (grant or reset). Our read-only status with a list flag goes beyond the references. Treat it as new design, not a copy.

## Moodle

Sources:
- https://docs.moodle.org/en/Quiz_reports
- https://docs.moodle.org/en/Quiz_overrides

- The Grades report lists students' attempts with overall grade and per-question grades. A selector shows only users who attempted, only enrolled users who have not, or all enrolled users. Links open each attempt for review.
- The page does not mention attempts remaining, lockout state, or next-attempt time. Staff must work these out from attempt count against the setting.
- Overrides (quiz page, More menu, Overrides) are listed in separate user and group sections. An override can set "Attempts allowed". A user override beats a group override; with several group overrides the most lenient wins. A "Reason for override" is visible to teachers in the override list.
- Consequence: Moodle's staff signal for "this learner's limit differs" is the overrides list, not the results list. The wait message is learner-facing only (see prior research).

## Canvas

Sources:
- https://it.umn.edu/node/152411 (search summary only, not fetched; 403 on direct fetch)
- https://community.instructure.com/t5/Instructor-Guide/How-do-I-use-the-Moderate-page-in-New-Quizzes/ta-p/616 (fetched, body empty)
- https://www.kent.edu/regional-campuses/quick-tip-set-makeup-quiz-individual-student
- https://rollins.teamdynamix.com/TDClient/1835/Portal/KB/PrintArticle?ID=153265

- New Quizzes has a Moderate tab on the quiz's Build page. A University of Minnesota guide (via search summary) says it tracks submission progress and shows how many attempts each student has taken.
- Per-student action: a Moderate button next to each name opens a panel where staff enter extra attempts. Reopening reopens the most recent attempt and keeps earlier responses. Bulk moderation is not supported in New Quizzes (search summary).
- Unconfirmed: exact column labels, any "attempts remaining" figure, any lockout flag or filter, and any wait display. I could not read the page body.
- Consequence: the staff view is per quiz and per student, tied to the grant action. It is not a cross-quiz learner view.

## Open edX

Sources:
- https://docs.openedx.org/projects/edx-platform/en/ulmo/references/docstrings/lms/lms.djangoapps.instructor.html
- https://dcas-openedx.onrender.com/docs/instructor_dashboard_task (third party, may be stale)

- Staff act through the instructor dashboard, Student Admin: reset a learner's attempts on a problem (for example 3 of 3 back to 0 of 3) or delete their state. The reset is logged as a server event.
- The learner sees "You have used N of M attempts" on each problem (prior research). I found no source confirming staff see the same count in a list. Staff mostly see it by viewing the problem as the learner, or by the reset tool.
- No wait exists, so no next-open time.

## Blackboard, Brightspace/D2L, TalentLMS

Not found. Searches this round returned nothing usable for staff attempt-status views in these systems, and I did not fetch their docs. TalentLMS has an article on viewing a user's previous test attempts (https://help.talentlms.com/hc/en-us/articles/360014574294-How-to-view-a-user-s-previous-test-attempts, in prior research) that covers attempt history only. Treat all three as unverified.

## Patterns across references

| Question | What the references do |
| --- | --- |
| Staff see used count | As attempt rows to review (Moodle, Canvas). Not as "N of M" for staff (unconfirmed everywhere). |
| Staff see remaining | Not confirmed in any. Staff compute it from the limit. |
| Staff see next-open time | Not found in any. The wait message is learner-facing. |
| List flag for locked-out learners | Not found. Moodle can filter to learners with no attempts, which is a different thing. |
| Staff relief | Per-learner grant or override (Moodle, Canvas) or reset (Open edX). Always paired with the view. |
| Where it lives | Per quiz, in the quiz's own staff area. No reference gives a per-learner page across quizzes. |

## What this means for our spec

- Our design (per-learner Courses tab table, a status line on the attempt review page, a list flag) fills a gap the references leave. No reference gives us wording to copy; write our own plain statuses ("2 of 3 attempts used", "No attempts left", "Next attempt opens <time>").
- The references pair view with action. Our settled read-only scope, with no hint towards course restart, is a deliberate difference. Expect staff to ask "what now?", which Moodle and Canvas answer with a grant. Say so in the spec as a known gap, not an oversight.
- Moodle's override list shows a "reason" so staff can see why a learner differs. We have no overrides, so nothing to show.
- Moodle's results list can filter by learners with no attempts. A flag on "no attempts left" for the learner and cohort lists is a close cousin: a derived state shown in a list. Prior art for a derived flag is thin, so keep the rule single-sourced in `attempt_decision` and test the list against it.
- Show the next-open time as a clock time. Moodle shows a clock time to learners, never a countdown; staff have no need for a live one.
- Unverified and worth a direct look before quoting: Canvas Moderate page columns, Blackboard, Brightspace, TalentLMS staff views.

status: ok
