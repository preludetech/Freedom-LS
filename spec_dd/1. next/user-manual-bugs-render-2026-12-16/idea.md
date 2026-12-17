# User manual bugs: render run 2026-12-16

A full user-manual render on 2026-12-16 and 2026-12-17 drove all 40 flows. No flow was stopped
by a bug. Each entry records what was seen and how to see it again. The fix is left to whoever
picks this up. Part A is product behaviour, part B is demo content and QA seeds that keep the
manual from showing realistic data, and part C is what the render itself needs.

Images named below are under `docs/user_manual/images/`.

## A. Product

### 1. A disturbed quiz attempt ends at different times for the learner and the educator

- **Seen in:** quiz-disturbance.
- **Expected:** the learner's result page and the educator's attempt page give the same end time.
- **Actual:** the same attempt ends at 04:51 on the learner's page and 02:51 on the educator's.
  A second attempt shows 04:55 and 02:55. The gap is two hours both times.
- **Reproduce:** as a learner, start a timed quiz with a disturbance rule and sign out. Read the
  end time on the learner's result page, then open the attempt as an educator.
- **Evidence:** `learner-leave-a-timed-quiz-07.png`,
  `educator-review-a-disturbed-quiz-attempt-06.png`.

### 2. The Quiz results table collapses the quiz when the attempt quick view opens

- **Seen in:** restart-a-learners-course (the page on reading an earlier course run), step 5.
- **Expected:** after an attempt is selected, the table keeps the quiz expanded with its
  attempts listed.
- **Actual:** with the quick view open at 1280px the table switches to its card layout and the
  quiz shows collapsed, so the selected attempt is no longer listed behind the panel.
- **Reproduce:** as an educator at 1280x800, open a learner's course, expand a quiz in Quiz
  results and select an attempt.
- **Evidence:** `educator-read-an-earlier-course-run-05.png`, compared with `-04.png`.

### 3. Bulk selection on the Learners page loses its ticks when the window narrows

- **Seen in:** deactivate-a-learner, step 13.
- **Expected:** learners ticked at desktop width show ticked as cards at phone width.
- **Actual:** the bar still says "2 selected" and the select-page box is ticked, but each card's
  box is unticked.
- **Reproduce:** as an educator, tick two learners at 1280px, then narrow the window to 375px.
- **Evidence:** none kept.

### 4. History names an actor by email address after the account gains a name

- **Seen in:** restart-a-learners-course, step 8.
- **Expected:** the "Learner registered for course" row names the actor "Amara Okafor", as the
  restart row beside it does.
- **Actual:** it shows `demodev@email.com` with the initial "D". The entry was written before
  the account had a name.
- **Reproduce:** write a History entry as a user with no name, give the user a name, then open
  the learner's History tab.
- **Evidence:** `educator-restart-a-learners-course-08.png`.

### 5. The educator's Paper shows each question's raw id

- **Seen in:** quiz-disturbance, educator page.
- **Actual:** a UUID sits under each question's text. Whether it is meant to show is undecided.
- **Evidence:** `educator-review-a-disturbed-quiz-attempt-04.png`.

### 6. Email footers name port 8000 whatever port serves the site

- **Seen in:** create-an-account, reset-a-password.
- **Actual:** the footer reads "FirstClass | 127.0.0.1:8000" while the link in the same email
  uses the serving port.
- **Evidence:** `learner-reset-a-password-05.png`.

### 7. Smaller things to check

- A course card's organisation chip for Northwind Logistics shows an "N" tile where Your Brand
  shows a logo. The organisation switcher shows "DemoDev" the same way. Either the
  organisations have no logo in the seed, or the logo isn't picked up.
- The audit log's "Role removed" row shows a generic person icon for Marcus Ellis and Vic Moyo
  instead of initials (`educator-read-the-audit-log-03.png`).
- A Learners list row shows 0% and "No recorded activity" for Ben Carter, whose seed sets 10%
  and 70% progress under two cohort registrations (`educator-deactivate-a-learner-04.png`).
- **Exit test** ignored one click made straight after a quiz page loaded. A second click
  worked. This may be automation timing.

## B. Demo content and QA seeds

Titles and people that read as made up now show in the manual, because the render writes what
the screen shows. Each is in the seed command or demo course named.

### 1. Demo courses whose content doesn't fit their new title

- "Stock Count Practice" still holds the topic "Planets and the sky" and quiz pages on the solar
  system (`learner-take-a-shuffled-quiz-*`).
- "Receiving Goods Basics" still has items titled Callouts, Pictures, YouTube Videos, Markdown
  Tables and Code Snippets, and the Pictures topic talks about Cotton components.
- "Standard Markdown - Demo Finance" and "Content Widgets - Demo Reference" were never retitled.
  The first shows on every learner dashboard under "Start here".
- "Workplace Communication" has quizzes about planets, prime numbers and aviation, and a topic
  titled "Inside the part".

### 2. Seeds that name things after the scenario under test

| Seed | What shows |
| --- | --- |
| `qa_create_extra_attempts_scenario` | "Extra attempts practice course" and cohort, "Capped quiz", "Capped quiz with wait", "Wait-only quiz". These are now the example on the extra-attempts page and its 20 images, and they sit in the educator Dashboard's Needs attention list on other pages. |
| `qa_create_disturbance_quizzes` | "Auto-mark quiz", "Alias quiz", "Limited auto-fail quiz", "Timed part", "First page", "Is this the first page of the quiz?". It also registers the admin persona as a learner. |
| `qa_create_mark_moderation_scenario` | "Moderation Practice Quiz M", "Quiz M questions", the option "Very Fast Rockets". Question versions are saved a day after the attempt started. |
| `qa_create_attempt_review_scenario` | "Aviation Safety Quiz B (legacy)", "C (revised)", "D (item removed)". The learner is in no cohort, and the questions record no commit. |
| `qa_create_multiselect_quiz_scoring`, `qa_create_form_question_types` | "QA Question Types Course", "QA All Question Types Form", "MC question", "Checkbox option A", "Multi-Select Quiz Scoring Cohort". The render renames 24 rows by hand for each capture and restores them. |
| `qa_create_course_content_preview` | Subtitle "Checking the content preview", "Communication Report Cohort", "Communication Clean Cohort", "Other org topic". |
| `qa_create_quiz_declaration_scenario` | Signer "QA Decl C"; learners B and C keep `qa-decl-…@example.com`. |
| `qa_create_retired_content_scenario` | "QA Retire Cohort", `qa.retire.a@example.com`. |
| `qa_create_course_restart_scenario` | Reason "QA: course restart scenario". |
| Other seeds | Categories and courses "QA Markdown Category", "QA Hostile Category", "QA Markdown Course", "QA Hostile Course", "QA Outline Course" on learner dashboards, the educator Courses list and course filters. |

### 3. Seeds that give learners placeholder emails or the wrong organisation

- `qa_create_report_cohort` gives learners `qa-report-learner-<org>-NN@email.com`. Other seeds
  give `access-report-…` and `access-clean-…`. The render renames nine users for each capture
  and restores them.
- Three seeds each create an Amara Okonkwo in Your Brand, and two create a Chidi Abara and a
  Giulia Marchetti, so the Learners list shows the same name several times.
- The Your Brand Staff list opens with three inactive rows that have no name, only
  `qa.role.a@yourbrand.test` to `qa.role.c@yourbrand.test`.
- `qa_create_fresh_course_learners` and several scenario seeds put the learner in the DemoDev
  organisation. The render moves the `Learner` row to Your Brand by hand so screens show the
  example organisation.
- "Workplace Communication" and "Workplace Safety Essentials" each appear twice in course
  filters, once per seed that creates them.

### 4. Seeds that can't set up their flow, or can't run twice

- `qa_create_retire_walkthrough_scenario` retires nothing and registers its cohort on no
  retired course. The render retires a topic, a question and a course through the ORM, then
  restores them.
- `qa_create_course_restart_scenario` leaves a restarted learner alone. Claire Dubois is now
  restarted, so the next render of that flow needs a fresh learner.
- A seed that takes `--email-a` resets the password of a persona the persona map already
  renamed. Run with its default email after the rename, it creates a second user and leaves the
  first as "Aisha Khan" with the email `replaced-165@persona-map.invalid`.
- `qa_create_multiselect_quiz_scoring` prints the wrong learner's email in its summary line.

## C. The render

- The dev server runs with `AUTH_PASSWORD_VALIDATORS` empty, so the password-rules screens
  can't be produced. `learner-create-an-account-03.png` and `learner-reset-a-password-06.png`
  are the old images, and the first shows the debug toolbar.
- Several flow map entries give `Start: /educator/learners`, which returns 404. The working path
  carries the organisation, as in `/educator/organisations/your-brand/learners`.
- Flow map entries still give persona display names such as "QA qa-open-course" and seed emails
  the persona map replaces.
- The extra-attempts, deadline-policy and attempt-review pages changed their worked example to
  whatever their seed now builds. When the seeds in part B are fixed, those pages need another
  render.
