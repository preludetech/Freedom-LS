# User manual bugs: render run 2026-12-13

A full user-manual render on 2026-12-13, with phone captures, met these problems. Each entry
records what was seen and how to see it again. The fix is left to whoever picks this up. Part A
is product behaviour; part B is demo content and QA seeds that kept the manual from showing
realistic data.

## A. Product

### 1. On a phone, the tab row hides later tabs with no cue

- **Seen in:** read-a-learners-history step 4 (learner page), educator-messaging-settings
  (cohort page).
- **Expected:** every tab can be found on a 375px screen, or the row shows there are more.
- **Actual:** the learner page shows Overview, Courses, Messages and Settings. **History** sits
  past the right edge. The cohort page hides **Settings** and **History** the same way. Only a
  sideways swipe reveals them, and nothing hints at it.
- **Reproduce:** at 375x812, as an organisation admin, open any learner's page or cohort's page.
- **Evidence:** `docs/user_manual/images/educator-read-a-learners-history-04-phone.png`.

### 2. Quiz declaration errors stay after the learner fixes them

- **Seen in:** quiz-declaration, learner page.
- **Expected:** the red messages under the declaration box and the name field clear once the
  box is ticked and the name typed.
- **Actual:** they stay on screen until the learner submits again.
- **Reproduce:** open a quiz with a declaration, select **Start** with the box unticked and the
  name empty, then tick the box and type the name.

### 3. The course outline doesn't show that a form has been started

- **Seen in:** resume-a-form.
- **Expected (by the old manual text):** a form the learner has started and left reads **In
  progress** in the course outline.
- **Actual:** the outline shows no state for it. The manual sentence was removed; whether the
  outline should show it is a product decision.
- **Reproduce:** as a learner, start a multi-page form, save page 1, leave, then open the course
  outline.

### 4. A mark moderator in another organisation gets a bare 404

- **Seen in:** moderate-a-quiz-mark, while moving seed data.
- **Expected:** a staff member whose only role can't open the educator interface for this
  organisation is told why.
- **Actual:** a mark moderator whose staff record belongs to another organisation gets a 404 on
  every educator page, with no message.
- **Reproduce:** give a user the Mark moderator role in organisation A while their staff record
  is in organisation B, then open `/educator/`.

### 5. Northwind Logistics course cards show initials instead of a logo

- **Seen in:** the learner dashboard and catalogue, early in the run.
- **Actual:** course cards for Northwind Logistics show "NL" initials where other organisations
  show their logo. This may be missing seed artwork rather than a code fault.
- **Reproduce:** as a learner who can see a Northwind Logistics course, open the dashboard.

### 6. The learner import screen shows a hard-coded example email

- **Seen in:** the learner import screen.
- **Actual:** the example row reads `grace@example.com`, written into `learner_import.py`, not
  taken from the site.

## B. Demo content and QA seeds

### 7. Demo content holds placeholder and tester text

Learners and educators see this text on screen. During the render it was renamed in the dev
database only; reloading `demo_content` brings it back.

- `functionality_demo_end_with_quiz`: questions "Some question blah blah", an option "CORRECT",
  topics "Content title 2 - Before Quiz", the quiz description "Nice things".
- `functionality_demo_presence_rule`: titles and text are tester notes ("Start here", "Inherits
  the part rule", "Leave it alone to see the warning dialog").
- The question-pool and content-preview quizzes: pages "Page 1" and "Page 2", a Node A-D
  "Example of a graph" chart, parts "Module one" and "Empty module".
- `functionality_demo_course_parts`: **Welcome** is due 31 Jan 2024, so every new learner sees
  **Missed deadline** on it.
- Course titles read "Functionality Demo - …" wherever an educator lists a learner's courses.

### 8. QA seeds build test-looking data outside the example organisation

These seeds create "QA …" names, `@qa.test` or `qa_*` emails, or organisations other than Your
Brand. The render moved and renamed their data by hand. Running a seed again brings the test
names back:

- `qa_create_direct_messaging_scenario` (Northside, Southside, Cohort A/B)
- `qa_create_learner_administration_scenario` ("Course Pub/Hid/Soon/Other", "Cohort A/B/C")
- `qa_create_course_restart_scenario` ("Ben Restart", "QA restart K1/K2")
- `qa_create_mark_moderation_scenario`, `qa_create_extra_attempts_scenario` and
  `qa_create_attempt_review_scenario`
- `qa_create_force_delete_users`, `qa_create_disturbance_quizzes` and
  `qa_create_multiselect_quiz_scoring`
- `qa_create_deadlines_seed`, `qa_create_retire_walkthrough_scenario` and
  `qa_create_audit_log_history`

Related faults:

- Several seeds find people and content by their original titles and emails. After a rename
  they create a second copy (moderation, extra attempts, attempt review) or stop
  (`qa_create_course_restart_scenario` looks topics up by their placeholder titles).
- `qa_create_fresh_course_learners`, run again on an email the persona map has already renamed,
  sets the password back to `testpass123`.
- Questions from `qa_create_attempt_review_scenario` and `qa_create_disturbance_quizzes` have no
  saved versions, so the attempt Paper reads "Version not recorded".
- Audit log entries keep the labels they were written with. Your Brand's log still names
  "Quinton Qbvonly", "Colin Cohortadmin" and "QA Preview Cohort" from before the renames.
