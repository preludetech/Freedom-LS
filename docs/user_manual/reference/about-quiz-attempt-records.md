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
  - docs/product/learner-tracking.md
  - docs/product/learner-experience.md
  - docs/product/educator-interface.md
  - docs/product/content-editing-workflow.md
  - freedom_ls/educator_interface/templates/educator_interface/panels/quiz_attempt_paper_region.html
  - docs/product/security-and-data-handling.md
captured: 9c374e9f1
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

## What every quiz attempt keeps

An attempt is one sitting of a quiz, from start to submission. Each one is kept as its own
record, so a learner's re-sits never replace earlier attempts. Nobody can change or delete an
attempt from the admin. The one exception is a superuser's force delete of the learner or their
account, which erases their attempts and records who did it in the audit log; see
[How to force delete a user](../admin/force-delete-a-user.md).

| Record | What it holds | Where you see it |
| --- | --- | --- |
| The paper served | The pages, the questions on each page and the order of each question's options, as this learner saw them. Saved before the first page appears, and never changed | The attempt, in the educator interface |
| Question versions | The wording, options and correct answers of each question at the moment the paper was saved | The attempt, in the educator interface |
| Answers and score | Each answer, the score, and whether the attempt passed | The attempt, the learner's course page and the cohort report |
| Start and finish | When the attempt started and when it was completed | The attempt, and the Django admin |
| Why it ended | **Learner submitted** or **Time ran out**, with the time limit that applied | The attempt, and the cohort report |
| Declaration | When the quiz asks for one: the declaration text shown, the name the learner typed, the time they signed and their IP address | The Django admin, on the attempt's record |

### The paper served

The paper is saved once, before the learner sees the first page, and the attempt follows it to
the end. A learner who leaves and comes back sees the same order. On a shuffled quiz, or one
that draws questions from a pool, it is the only record of which questions this learner got and
in what order. The educator interface shows the attempt in that order.

An attempt made before the system kept the paper says so on the attempt, and shows the quiz in
its written order.

### Question versions

Every change to a question makes a new version, a typo fix included. The paper points at the
version the learner was served. An attempt already under way keeps its versions when the quiz
is edited, so an edit reaches only attempts started after it. Stored scores are never
recalculated. A cohort report is the exception: it counts answers against the question as it
reads now.

### Why the attempt ended

**Learner submitted** means the learner selected **Submit**. **Time ran out** means the quiz's
time limit ended the attempt, and the answers saved by then were marked. A learner who submits
after the time is up is recorded as **Time ran out**.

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
| Automatic exits | Each time a presence rule took the learner off a topic or quiz: when they last interacted, when the rule ran out, the rule's timeout, warning and exit, and whether the page's countdown or the server's check caught it | The Django admin, under **Auto exits** |
| Question detail views | Each time a staff member viewed quiz questions, options or correct answers: who, which quizzes and where | The **Audit log**, as **Question detail viewed** |
| Last active | When each person last used the site while signed in. **Never** for someone who has not, shown as a dash in the Django admin | The learner's quick view in the educator interface, and the Users list and each user's page in the Django admin |

### Automatic exits

A course author can require learners to keep interacting with a topic or quiz. When the
learner stops, a warning counts down, then the system sends them to their dashboard or signs
them out. Each exit is kept and can't be changed. The quiz attempt itself stays open, and answers
not yet saved on the page are lost.

### Question detail views

Only staff with the **Question bank viewer** role see quiz questions, options and correct
answers. That covers course previews, a cohort's Report tab and a learner's attempt. A
superuser sees them too, without the role. An organisation admin gives the role; see
[How to give access to quiz questions](../educator/give-access-to-quiz-questions.md). Every view
writes an entry in the viewer's organisation's **Audit log**, superusers included. The log covers
views in the educator interface only, not the cohort report PDF, which holds no question detail.

### Last active

The time moves when the person uses any page while signed in, in any organisation on the site.
By default it is updated at most once every five minutes, so treat it as accurate to a few minutes. It is
not the learner's latest course activity.

## Related pages

- [How to review a quiz attempt](../educator/review-a-quiz-attempt.md)
- [How to shuffle a quiz](../author/shuffle-a-quiz.md)
- [How to draw quiz questions from a pool](../author/draw-quiz-questions-from-a-pool.md)
- [How to require a quiz declaration](../author/require-a-quiz-declaration.md)
- [How to set a quiz time limit](../author/set-a-quiz-time-limit.md)
- [How to limit quiz attempts](../author/limit-quiz-attempts.md)
- [How to set an inactivity rule](../author/set-an-inactivity-rule.md)
- [How to review automatic exits](../admin/review-automatic-exits.md)
- [How to force delete a user](../admin/force-delete-a-user.md)
- [About educator roles](about-educator-roles.md)
- [How to view quiz questions](../educator/view-quiz-questions.md)
