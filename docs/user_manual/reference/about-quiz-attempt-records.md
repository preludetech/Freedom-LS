---
kind: concept
audience:
  - educator
  - admin
  - author
source_files:
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/enums.py
  - freedom_ls/form_engine/served_paper.py
  - freedom_ls/form_engine/admin.py
  - freedom_ls/form_engine/config.py
  - freedom_ls/learner_progress/models.py
  - freedom_ls/learner_progress/admin.py
  - freedom_ls/audit_log/actions.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/accounts/models.py
  - freedom_ls/accounts/middleware.py
  - freedom_ls/accounts/config.py
  - freedom_ls/accounts/admin.py
  - freedom_ls/learner_progress/force_delete.py
  - freedom_ls/educator_interface/panels/learner/last_active.py
  - freedom_ls/educator_interface/panels/learner/quiz_attempt.py
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/quiz_attempt.html
  - freedom_ls/reports/templates/reports/partials/learner_detail.html
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - docs/product/security-and-data-handling.md
  - freedom_ls/learner_progress/mark_moderation.py
  - freedom_ls/learner_progress/disturbance.py
  - freedom_ls/learner_progress/signals.py
  - freedom_ls/educator_interface/panels/common/badges.py
  - freedom_ls/educator_interface/templates/educator_interface/partials/quiz_attempt_version.html
  - freedom_ls/learner_progress/extra_attempts.py
  - freedom_ls/educator_interface/panels/learner/learner_course.py
captured: d4da4f9ac
---

# About quiz attempt records

Understand what the learning system keeps about every quiz attempt, and where you can read it,
so you can answer an auditor's question about who sat what.

## Who this is for

- **Educator**, to read a learner's attempt and know what it shows.
- **Administrator**, to find the records an audit asks for, and to know which ones only the
  Django admin shows.
- **Course author**, to know what editing, shuffling or drawing a quiz's questions does to
  attempts already made.

## How an attempt runs

An attempt is one sitting of a quiz, from start to submission. At its centre is the **paper**:
the questions this learner was given, in the order they were given them.

![Timeline: the learner starts the quiz, a paper is made by the quiz's settings, the learner answers on that paper, submits or runs out of time, and the answers are marked against that paper. The next attempt gets a new paper.](../images/reference-about-quiz-attempt-records-lifecycle.drawio.svg)

*How a quiz attempt runs, from start to marking.*

1. **The learner starts the quiz.**
2. **A paper is made.** The quiz's settings decide which questions go on it and in what order.
   A quiz may pick a few questions from a larger set on each page, favouring the ones this
   learner has had least in earlier attempts, and may shuffle
   the pages, the questions and the answer options. A quiz with none of these settings gives
   every learner the same paper, in the order it was written.
3. **The learner answers the questions on that paper.** Each answer belongs to this paper. A
   learner who leaves and comes back finds the same paper, in the same order.
4. **The learner submits, or something else ends the attempt.** The time limit can run out, or
   the learner can leave a quiz that ends attempts on a disturbance. See
   [Why the attempt ended](#why-the-attempt-ended).
5. **The answers are marked against that paper.** The score counts the questions on the paper,
   with the wording the learner saw, even if the quiz has been edited since.

The next attempt starts again at step 1, with a new paper made by the same settings. On a quiz
that picks or shuffles questions, it can hold different questions in a different order.

## What every quiz attempt keeps

An attempt is one sitting of a quiz, from start to submission. Each one is kept as its own
record, so a learner's re-sits never replace earlier attempts. Nobody can change or delete an
attempt from the admin. The one exception is a superuser's force delete of the learner or their
account, which erases their attempts and their extra attempts, and records who did it in the audit log; see
[How to force delete a user](../admin/force-delete-a-user.md).

| Record | What it holds | Where you see it |
| --- | --- | --- |
| The paper | The pages, the questions on each page and the order of each question's options, as this learner saw them. Made when the attempt starts, and never changed | The attempt, in the educator interface |
| Question versions | The wording, options and correct answers of each question when the paper was made, with when each version was saved and the commit it came from | The attempt, in the educator interface: each question shows the wording the learner answered |
| Answers and score | Each answer, the score, and whether the attempt passed | The attempt, the learner's course page and the cohort report |
| Pass mark | The quiz's pass mark when the attempt ended. An attempt completed before the learning system recorded this has none | The attempt, beside the pass mark set now, when the two differ |
| Mark moderations | Each change a mark moderator made to one question's mark: the new mark, who made it, when and why. The system's own mark is kept unchanged beside it | The attempt, in each question's mark details, and the cohort report PDF's moderation record |
| Start and finish | When the attempt started and when it was completed | The attempt, and the Django admin |
| Why it ended | **Learner submitted**, **Time ran out**, **Course restarted**, **Disturbance: failed** or **Disturbance: marked**. With the time limit that applied, and for a disturbance, how and when the learner left | The attempt, and the cohort report |
| Declaration | When the quiz asks for one: the declaration text shown, the name the learner typed, the time they signed and their IP address | The Django admin, on the attempt's record |

### The paper

The paper is made once, when the attempt starts, and the attempt keeps it to the end. On a
shuffled quiz, or one that picks questions from a larger set, the paper is the only record of
which questions this learner got and in what order. The educator interface shows the attempt in
that order.

An attempt made before the learning system kept papers says so on the attempt, and shows the
quiz in its written order.

### Question versions

Every change to a question makes a new version, a typo fix included. The paper records the
version the learner was given. An attempt already under way keeps its versions when the quiz
is edited, so an edit reaches only attempts started after it.

Each question on the attempt's paper shows the wording the learner answered. A badge above a
question says when it has changed: **Changed since this attempt** when it has been revised, or
**Retired** when it has been withdrawn. An attempt made before
the learning system kept papers takes the version from each answer, and shows the question as
that version read. See
[How to review a quiz attempt](../educator/review-a-quiz-attempt.md). Stored scores are never
recalculated. A cohort report is the exception: it counts answers against the question as it
reads now.

### Pass mark

An attempt passes or fails against the pass mark the quiz has now. Its **Summary** shows that pass
mark. When the quiz had a different one as the attempt ended, the **Summary** shows both, so you can
see why a result changed.

### Mark moderations

A mark moderator can award or remove the mark for one question, giving a reason. The moderated
mark then counts wherever the attempt's score or result shows, for the learner and for staff.
The system's own mark and score are never overwritten, and the attempt shows them beside the
moderated ones. A later change replaces an earlier one, which stays in the question's history.
Each change is recorded in the **Audit log**. See
[How to moderate a quiz mark](../educator/moderate-a-quiz-mark.md) and
[How to review a quiz attempt](../educator/review-a-quiz-attempt.md).

### Why the attempt ended

The attempt's **Summary** shows the reason as **Completion reason**.

- **Learner submitted**: the learner selected **Submit**.
- **Time ran out**: the quiz's time limit ended the attempt, and the answers saved by then were
  marked. A learner who submits after the time is up is recorded as **Time ran out**.
- **Course restarted**: the learner's course was restarted while the attempt was still open. The
  attempt was marked with the answers saved by then, and stays with the earlier run of the
  course.
- **Disturbance: failed**: the quiz is set to fail an attempt the learner leaves, and they left.
  The attempt scores 0. Its question marks still show, with a note that they are not counted.
- **Disturbance: marked**: the quiz is set to mark an attempt the learner leaves, and they left.
  The answers saved by then were marked.

A disturbance applies only to a quiz under an [inactivity rule](../author/set-an-inactivity-rule.md).
The learner leaves by signing out, by being exited for inactivity, or by staying away from the
quiz past the rule's timeout. For a disturbance the **Summary** also shows **Triggered by**
(**Signed out**, **No activity (auto exit)** or **Away from the quiz**) and **Disturbed at**, the
time the learner left. The attempt ends even if the learner never comes back.

### The declaration

The record keeps the text exactly as the learner read it, even if the author changes the wording
later. The typed name is not checked against the learner's account. It is evidence that the
learner made the declaration, not proof of who they are. The educator interface does not show it
yet.

## Records kept alongside the attempt

These belong to the learner or to the staff member, not to one attempt. An audit often needs
them with it.

| Record | What it holds | Where you see it |
| --- | --- | --- |
| Automatic exits | Each time a presence rule took the learner off a topic or quiz: when they last interacted, when the rule ran out, the rule's timeout, warning and exit, and whether the page's countdown or the server's check caught it | The learner's course page in the educator interface, under **Automatic exits** |
| Extra attempts | Each time staff gave a learner extra attempts at a quiz, or revoked unused ones: how many, the reason, who did it and when, and whether it ended the wait before the next attempt. Kept for one run of the course, and can't be changed | The learner's course page in the educator interface, and the **Audit log** as **Extra quiz attempts given** or **Extra quiz attempts revoked** |
| Question detail views | Each time a staff member viewed quiz questions, options or correct answers: who, which quizzes and where | The **Audit log**, as **Question detail viewed** |
| Last active | When each person last used the site while signed in. **Never** for someone who has not, shown as a dash in the Django admin | The learner's quick view in the educator interface, and the Users list and each user's page in the Django admin |

### Automatic exits

A course author can require learners to keep interacting with a topic or quiz. When the
learner stops, a warning counts down, then the system sends them to their dashboard or signs
them out. Each exit is kept and can't be changed. [How to review automatic
exits](../educator/review-automatic-exits.md) shows where to read them. The quiz attempt itself stays open, unless the
quiz is set to end it then (see [Why the attempt ended](#why-the-attempt-ended)), and answers not
yet saved on the page are lost.

### Question detail views

Only staff with the **Question bank viewer**, **Mark moderator** or **Content maintainer** role
see quiz questions, options and correct answers. That covers course previews, a cohort's Report tab and a learner's attempt. A
superuser sees them too, without the role. An organisation admin gives the first two roles; see
[How to give access to quiz questions](../educator/give-access-to-quiz-questions.md). Every view
writes an entry in the viewer's organisation's **Audit log**, superusers included. Previewing a
quiz in a course that organisation can't use writes a site-wide entry instead. The log covers
views in the educator interface only, not the cohort report PDF, which holds no question detail.

### Last active

The time moves when the person uses any page while signed in, in any organisation on the site.
By default it is updated at most once every five minutes, so treat it as accurate to a few minutes. It is
not the learner's latest course activity.

## Related pages

- [How to review a quiz attempt](../educator/review-a-quiz-attempt.md)
- [How to moderate a quiz mark](../educator/moderate-a-quiz-mark.md)
- [How to give a learner extra quiz attempts](../educator/give-extra-quiz-attempts.md)
- [How to shuffle a quiz](../author/shuffle-a-quiz.md)
- [How to draw quiz questions from a pool](../author/draw-quiz-questions-from-a-pool.md)
- [How to require a quiz declaration](../author/require-a-quiz-declaration.md)
- [How to set a quiz time limit](../author/set-a-quiz-time-limit.md)
- [How to limit quiz attempts](../author/limit-quiz-attempts.md)
- [How to set an inactivity rule](../author/set-an-inactivity-rule.md)
- [How to end a quiz attempt when the learner leaves](../author/set-quiz-disturbance.md)
- [How to review a disturbed quiz attempt](../educator/review-a-disturbed-quiz-attempt.md)
- [How to review automatic exits](../educator/review-automatic-exits.md)
- [How to force delete a user](../admin/force-delete-a-user.md)
- [About content ids](about-content-ids.md)
- [About educator roles](about-educator-roles.md)
- [How to view quiz questions](../educator/view-quiz-questions.md)
