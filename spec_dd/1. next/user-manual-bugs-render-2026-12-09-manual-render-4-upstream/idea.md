# Bugs in Freedom-LS met while rendering the manual (manual-render-4)

A manual render of ten flows in First Class LMS met these bugs in Freedom-LS screens. No code was
changed during the render. Each bug names the manual capture that shows it, under
`docs/user_manual/` in First Class LMS.

## 1. A cohort admin can't give extra quiz attempts

**Observed.** Naledi Dlamini is cohort admin of "RPC (MR) Exam Preparation January 2027" and can
change her learners' course registrations. On a learner's course page, the **Actions** column of
**Quiz results** stays empty for her: no **Give extra attempts**. Riaan Botha, an organisation
admin, sees the button on the same page. The action's permission check asks about the whole
organisation (`permission_object` in
`educator_interface/panels/learner/extra_attempts_actions.py`), so a cohort-level role never
passes, although the same permission checked against the learner does.

**Expected.** Staff who may change a learner's course registration can give that learner extra
attempts, whether their role is held on the organisation or on the learner's cohort.

**Why it matters.** Cohort admins are the staff closest to the learner, and the manual tells
learners to ask their educator for extra attempts. The render had Riaan give them instead.

**Evidence.** `images/author-limit-quiz-attempts-02.png` (Naledi's view, empty Actions column).
Reproduce: run `qa_manual_quiz_settings`, sign in as `naledi.dlamini@yourbrand.test`, open Carmen
Februarie's RPC Airspace Module page.

## 2. The inactivity warning hides the page behind a full-width course outline

**Observed.** On "Before You Begin" (45-second rule, 20-second warning) at 1280x800, when the
**Are you still there?** window opens, the course outline stretches across the whole page and
the topic's content disappears behind the window's backdrop. Before the warning, the outline is
a narrow left column.

**Expected.** The page keeps its layout while the warning is open.

**Why it matters.** The learner can't see where they were, and the manual's warning capture shows
a broken page.

**Evidence.** `images/learner-stay-active-on-a-timed-page-04.png`. Reproduce: run
`qa_manual_inactivity_auto_exit`, sign in as `ayanda.khoza@yourbrand.test`, open
`/courses/fc-rpc-exam-revision/`, expand **Supervised Revision** in the outline, and wait 25
seconds.

## 3. A quiz with no pass mark shows "None" as its pass mark

**Observed.** On a learner's course page, the **Quiz results** table shows **None** in the
**Pass mark** column for a quiz without a pass mark. The quiz attempt's quick view says **No pass
mark** for the same quiz.

**Expected.** Words a person reads, matching the quick view: "No pass mark", or a dash.

**Evidence.** `images/author-set-a-quiz-pass-mark-04.png` and `-05.png` (Human Factors
Self-Check).

## 4. Two "Accounts" groups on Site administration

**Observed.** Site administration lists two groups named **Accounts**: one holding only **Email
addresses**, and one holding **Legal consents**, **Site signup policys** and **Users**.

**Expected.** One group, or two groups with names that tell them apart.

**Evidence.** `images/admin-force-delete-a-user-02.png`,
`full_page/admin-open-the-admin-panel-step-03-full-page.png`.

## 5. "Site signup policys" is misspelt

**Observed.** The admin lists the model as **Site signup policys**.

**Expected.** **Site signup policies**.

**Evidence.** As for bug 4.

## 6. Effective deadline policy shows code names, not setting names

**Observed.** On a course progress record in the admin, **Effective deadline policy** lists each
setting by its code name: `mark_overdue`, `close_items`, `end_course_access`, `grace_window`,
`after_access_ended` and so on. The deadline config forms name the same settings **Mark
overdue**, **Close items**, **End course access**, **Grace window** and **After access ended**.

**Expected.** The same labels the forms use, so an administrator can match each line to the
setting they chose.

**Why it matters.** The manual has to translate the code names for the reader.

**Evidence.** `images/admin-set-a-deadline-policy-08.png`. Reproduce: run
`qa_manual_set_a_deadline_policy`, add a course deadline config for UASOC Operations Manual
Workshop, then open Nokuthula Mabena's course progress record for that course.
