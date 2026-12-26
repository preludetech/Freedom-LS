# Flow map (shape defined in the user-docs plugin's resources/flow_map.md)

## create-an-account

- Topic: Signing in
- Focus: Sign up with an email address and a password, confirm the email, and reach the dashboard.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py shell -c "from freedom_ls.accounts.models import User; User.objects.filter(email__in=['sam.taylor@yourbrand.test']).delete()"
- Start: /accounts/signup/
- Personas:
  - sam | learner | sam.taylor@yourbrand.test | Learning-path-2026 | Sam Taylor  # pragma: allowlist secret
- Actors:
  1. sam -> learner/create-an-account.md
- Concepts:
  - reference/about-sign-in-and-passwords.md | sign-in, passwords and the lockout

## reset-a-password

- Topic: Signing in
- Focus: Choose a new password through the link emailed to the learner.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email rory.flynn@yourbrand.test --course-slug warehouse-induction
- Start: /accounts/login/
- Personas:
  - rory | learner | rory.flynn@yourbrand.test | manual-pass-2026 | Rory Flynn  # pragma: allowlist secret
- Actors:
  1. rory -> learner/reset-a-password.md
- Concepts:
  - reference/about-sign-in-and-passwords.md | sign-in, passwords and the lockout

## navigate-to-educator-interface

- Topic: Getting around
- Focus: Open the educator Dashboard from the user menu; not what the Dashboard's panels show.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /
- Personas:
  - eve | educator | elena.rossi@yourbrand.test | manual-pass-2026 | Elena Rossi  # pragma: allowlist secret
- Actors:
  1. eve -> educator/navigate-to-the-educator-interface.md

## open-the-admin-panel

- Topic: Getting around
- Focus: Open the Admin Panel from the user menu; not what the dashboard cards count.
- Seed: uv run python manage.py qa_create_seeded_courses
- Start: /
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> admin/open-the-admin-panel.md

## open-a-course

- Topic: Getting around
- Focus: Open a registered course from the dashboard at the next item; not opening an item from a saved link.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email ines.duarte@yourbrand.test --course-slug receiving-goods
- Start: /
- Personas:
  - learner | learner | ines.duarte@yourbrand.test | manual-pass-2026 | Ines Duarte  # pragma: allowlist secret
- Actors:
  1. learner -> learner/open-a-course.md

## open-a-cohort-report

- Topic: Getting around
- Focus: Make a cohort's PDF report, download it, and read each of its pages.
- Seed: uv run python manage.py qa_create_course_content_preview; uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/organisations/your-brand/cohorts
- Personas:
  - nina | educator | nadia.hassan@yourbrand.test | manual-pass-2026 | Nadia Hassan  # pragma: allowlist secret
- Actors:
  1. nina -> educator/open-a-cohort-report.md
- Uses:
  - nina | navigate-to-educator-interface

## continue-a-course

- Topic: Courses and content
- Focus: Work through a course's items in order and read the Course outline; not a locked item opened from a saved link, and not retrying a failed quiz.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email chloe.martin@yourbrand.test --course-slug warehouse-induction
- Start: /courses/warehouse-induction/
- Personas:
  - learner | learner | chloe.martin@yourbrand.test | manual-pass-2026 | Chloe Martin  # pragma: allowlist secret
- Actors:
  1. learner -> learner/continue-a-course.md
- Uses:
  - learner | open-a-course

## read-a-course-details-page

- Topic: Courses and content
- Focus: Read what a course covers on its details page; not its reference material.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email kofi.mensah@yourbrand.test --course-slug forklift-operator-refresher
- Start: /
- Personas:
  - learner | learner | kofi.mensah@yourbrand.test | manual-pass-2026 | Kofi Mensah  # pragma: allowlist secret
- Actors:
  1. learner -> learner/read-a-course-details-page.md

## view-course-content

- Topic: Courses and content
- Focus: Open a course's Content tab and see its parts, topics and quizzes; not the Courses list's other columns.
- Seed: uv run python manage.py qa_create_course_content_preview; uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/organisations/your-brand/courses
- Personas:
  - nina | educator | nadia.hassan@yourbrand.test | manual-pass-2026 | Nadia Hassan  # pragma: allowlist secret
- Actors:
  1. nina -> educator/view-course-content.md
- Uses:
  - nina | navigate-to-educator-interface

## comment-on-course-content

- Topic: Courses and content
- Focus: Comment on a topic in its preview, on selected text and on the whole page, tag the comment, reply to a colleague's, and show the comments already resolved; not resolving one, stepping through the previews or finding the comments in the Audit log.
- Seed: uv run python manage.py qa_create_course_content_preview; uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/organisations/your-brand/courses
- Personas:
  - nina | educator | nadia.hassan@yourbrand.test | manual-pass-2026 | Nadia Hassan  # pragma: allowlist secret
- Actors:
  1. nina -> educator/comment-on-course-content.md
- Uses:
  - nina | view-course-content
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## triage-content-comments

- Topic: Courses and content
- Focus: Work through the Content comments page as a content maintainer: filter the list, reply to a comment, resolve it, reopen one and download the list as CSV; not giving the role, commenting in a preview or reading the Audit log.
- Seed: uv run python manage.py qa_create_course_content_preview
- Start: /educator/organisations/your-brand/content-comments
- Personas:
  - nomvula | educator | nomvula.dube@yourbrand.test | manual-pass-2026 | Nomvula Dube  # pragma: allowlist secret
- Actors:
  1. nomvula -> educator/triage-content-comments.md
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## add-media-to-a-topic

- Topic: Courses and content
- Focus: Write each media widget into a topic and see what learners get; the course files and how they are loaded are linked to About loading course content, not repeated.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email maria.santos@yourbrand.test --course-slug receiving-goods
- Start: /courses/receiving-goods/2/
- Personas:
  - author | author | none | none | Course author
  - mia | learner | maria.santos@yourbrand.test | manual-pass-2026 | Maria Santos  # pragma: allowlist secret
- Actors:
  1. author -> author/add-media-to-a-topic.md
- Concepts:
  - reference/about-loading-course-content.md | how course files are loaded

## minimum-learning-time

- Topic: Courses and content
- Focus: Set a minimum learning time, meet one as a learner, and read a learner's learning time on their course page; reaching that page is one linked step.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email mina.park@yourbrand.test --course-slug safe-lifting-at-work
- Start: /courses/safe-lifting-at-work/
- Personas:
  - author | author | none | none | Course author
  - mina | learner | mina.park@yourbrand.test | manual-pass-2026 | Mina Park  # pragma: allowlist secret
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. author -> author/set-a-minimum-learning-time.md
  2. mina -> learner/meet-a-minimum-learning-time.md
  3. ada -> educator/see-a-learners-learning-time.md
- Uses:
  - mina | open-a-course
  - ada | navigate-to-educator-interface

## save-a-content-repo

- Topic: Courses and content
- Focus: Save a branch of a content repo from the Admin Panel, read its counts, and find out why a save failed; adding a content repo and writing course files are left out.
- Seed: uv run python manage.py qa_create_content_repo_scenario
- Start: /admin/freedom_ls_content_engine/contentrepo/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> admin/save-a-content-repo.md
- Uses:
  - ada | open-the-admin-panel
- Concepts:
  - reference/about-loading-course-content.md | how content is loaded

The seed's clone URL is made up, so a save of it fails unless the capture run answers for that host.
Start the server and a `db_worker` from a throwaway script that wraps
`freedom_ls.content_engine.repo_clone._fetch_branch` to read a local git repo in place of that URL,
with `TASKS` on the database backend so that **Running** shows. Use an empty database, named with
`DEV_DB_NAME`, so that the list and the counts hold only this flow's content.

## retire-content

- Topic: Courses and content
- Focus: Retire a topic, a quiz question or a whole course, and spot the retired content in a cohort's report and on a learner's page.
- Seed: uv run python manage.py qa_create_retire_walkthrough_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - author | author | none | none | Course author
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. author -> author/retire-course-content.md
  2. ada -> educator/spot-retired-content.md
- Uses:
  - ada | open-a-cohort-report
- Concepts:
  - reference/about-content-ids.md | why content keeps an id
  - reference/about-loading-course-content.md | how content is loaded

## follow-a-learners-progress

- Topic: Learner progress
- Focus: Find a learner and read their progress on one course: the Progress card, Quiz results and the dated Completed items. Leaves out opening a quiz attempt.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_report_cohort --cohort-name "Intake October 2027" --num-learners 9 --course-slug warehouse-induction --num-flagged 3 --organisation-slug your-brand
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/follow-a-learners-progress.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-learner-progress-and-at-risk-flags.md | how progress, status and at-risk flags are worked out

## read-a-learners-form-answers

- Topic: Learner progress
- Focus: Open one learner's submitted form from the Form answers panel on their course page, read each answer, and download a file they attached; not quiz attempts, and not the roles that give access to questions.
- Seed: uv run python manage.py qa_create_form_answers_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/read-a-learners-form-answers.md
- Uses:
  - ada | follow-a-learners-progress

## message-a-learner

- Topic: Messaging
- Focus: Start a conversation with a learner from their Messages tab, and as the learner reply to it; the Read only and admin-oversight notes are left out.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - eve | educator | elena.rossi@yourbrand.test | manual-pass-2026 | Elena Rossi  # pragma: allowlist secret
  - lena | learner | lerato.molefe@yourbrand.test | manual-pass-2026 | Lerato Molefe  # pragma: allowlist secret
- Actors:
  1. eve -> educator/message-a-learner.md
  2. lena -> learner/reply-to-a-message.md
- Uses:
  - eve | navigate-to-educator-interface

## start-a-conversation-from-the-messages-page

- Topic: Messaging
- Focus: Start a conversation from the Messages page, finding the person by name, email or cohort in the New message dialog. The example learner is in three of the educator's cohorts and has no conversation with her yet; messaging from the learner's page is left to message-a-learner.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /messages/
- Personas:
  - eve | educator | elena.rossi@yourbrand.test | manual-pass-2026 | Elena Rossi  # pragma: allowlist secret
- Actors:
  1. eve -> educator/start-a-conversation-from-the-messages-page.md
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## configure-messaging

- Topic: Messaging
- Focus: Choose who learners can start a conversation with in the Admin Panel; how the site, cohort and learner levels combine is left to About educator roles. Part 2: a learner starts a conversation with an educator the settings allow.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /admin/freedom_ls_messaging_policy/sitemessagingconfig/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
  - lena | learner | lerato.molefe@yourbrand.test | manual-pass-2026 | Lerato Molefe  # pragma: allowlist secret
- Actors:
  1. ada -> admin/choose-who-learners-can-message.md
  2. lena -> learner/start-a-conversation.md
- Uses:
  - ada | open-the-admin-panel
- Concepts:
  - reference/about-messaging-settings.md | messaging settings and how their levels combine | Messaging
  - reference/about-educator-roles.md | educator roles | Users and roles

## read-a-learners-conversations

- Topic: Messaging
- Focus: Read a learner's conversations with their other educators from the learner's Messages tab; the History tab record of each reading is left to the audit log pages.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - orla | educator | oliver.grant@yourbrand.test | manual-pass-2026 | Oliver Grant  # pragma: allowlist secret
- Actors:
  1. orla -> educator/read-a-learners-conversations.md
- Uses:
  - orla | navigate-to-educator-interface

## educator-messaging-settings

- Topic: Messaging
- Focus: Set who learners can message for the organisation, a cohort, a learner and one course registration, in the educator interface.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/organisations/your-brand/organisation-settings
- Personas:
  - orla | educator | oliver.grant@yourbrand.test | manual-pass-2026 | Oliver Grant  # pragma: allowlist secret
- Actors:
  1. orla -> educator/set-who-learners-can-message.md
- Uses:
  - orla | navigate-to-educator-interface
- Concepts:
  - reference/about-messaging-settings.md | messaging settings and how their levels combine | Messaging
  - reference/about-educator-roles.md | educator roles | Users and roles

## organisation-settings

- Topic: Organisation settings
- Focus: Rename the organisation, change and remove its logos, and edit its About text, on the Profile tab of the Organisation settings page. Leaves out the Settings tab.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/organisations/your-brand/organisation-settings
- Personas:
  - orla | educator | oliver.grant@yourbrand.test | manual-pass-2026 | Oliver Grant  # pragma: allowlist secret
- Actors:
  1. orla -> educator/change-your-organisations-logos-and-bio.md
- Uses:
  - orla | navigate-to-educator-interface

## turn-registration-rules-on-or-off

- Topic: Organisation settings
- Focus: Switch the organisation's registration rules on or off from the Registration rules panel on the Settings tab of Organisation settings; writing the rules is left out.
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/organisations/your-brand/organisation-settings
- Personas:
  - orla | educator | oliver.grant@yourbrand.test | manual-pass-2026 | Oliver Grant  # pragma: allowlist secret
- Actors:
  1. orla -> educator/turn-registration-rules-on-or-off.md
- Uses:
  - orla | navigate-to-educator-interface

## take-a-quiz

- Topic: Quizzes
- Focus: Start a quiz, answer each page, submit and read the result; a time limit, a declaration or a leave rule is a short note on this page, never steps of its own.
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test --extra-course-slug stock-counting
- Start: /courses/stock-counting/
- Personas:
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
- Actors:
  1. ana -> learner/take-a-quiz.md
- Uses:
  - ana | open-a-course

## resume-a-form

- Topic: Quizzes
- Focus: Leave a form part-way through and come back to the saved answers.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email rachel.ndlovu@yourbrand.test --course-slug stock-counting
- Start: /courses/stock-counting/
- Personas:
  - rae | learner | rachel.ndlovu@yourbrand.test | manual-pass-2026 | Rachel Ndlovu  # pragma: allowlist secret
- Actors:
  1. rae -> learner/resume-a-form.md
- Uses:
  - rae | open-a-course

## shuffle-a-quiz

- Topic: Quizzes
- Focus: Shuffle a quiz's pages, questions and answer options, and keep an option or a passage with its questions in place; how content reaches the site is a link to About loading course content.
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test --extra-course-slug stock-counting
- Start: /courses/stock-counting/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
- Actors:
  1. author -> author/shuffle-a-quiz.md
  2. ana -> none
- Uses:
  - ana | open-a-course
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## draw-quiz-questions

- Topic: Quizzes
- Focus: Make each attempt draw a set number of questions, or grouped passages, from a quiz page; how content reaches the site is a link to About loading course content.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test --extra-course-slug shipping-documents
- Start: /courses/shipping-documents/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
- Actors:
  1. author -> author/draw-quiz-questions-from-a-pool.md
  2. ana -> none
- Uses:
  - ana | open-a-course
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-declaration

- Topic: Quizzes
- Focus: Require learners to sign a declaration before each quiz attempt, with your own wording or the site's default; the learner page signs once, on one quiz.
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test
- Start: /courses/assessment-integrity/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
- Actors:
  1. author -> author/require-a-quiz-declaration.md
  2. ana -> none
- Uses:
  - ana | open-a-course
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-time-limit

- Topic: Quizzes
- Focus: Set a time limit on a quiz and see what learners see when it runs out.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test --extra-course-slug hazardous-goods-handling
- Start: /courses/hazardous-goods-handling/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
- Actors:
  1. author -> author/set-a-quiz-time-limit.md
  2. ana -> none
- Uses:
  - ana | open-a-course

## quiz-pass-mark

- Topic: Quizzes
- Focus: Set the pass mark a quiz attempt must reach, and see what learners see when an attempt passes, fails or the quiz has no pass mark.
- Seed: uv run python manage.py qa_create_multiselect_quiz_scoring
- Start: /courses/complaint-handling-essentials/1/complete
- Personas:
  - author | author | none | none | Course author
  - quinn | learner | grace.mokoena@yourbrand.test | grace.mokoena@yourbrand.test | Grace Mokoena  # pragma: allowlist secret
  - fran | learner | daniel.smit@yourbrand.test | daniel.smit@yourbrand.test | Daniel Smit  # pragma: allowlist secret
- Actors:
  1. author -> author/set-a-quiz-pass-mark.md

## quiz-attempt-limits

- Topic: Quizzes
- Focus: Limit how many attempts a learner has at a quiz and how long they wait after a failed one; extra attempts are left to the give-extra-quiz-attempts page.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test --extra-course-slug delivery-schedules
- Start: /courses/delivery-schedules/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
- Actors:
  1. author -> author/limit-quiz-attempts.md
  2. ana -> learner/retake-a-quiz.md
- Uses:
  - ana | open-a-course

## quiz-show-incorrect

- Topic: Quizzes
- Focus: Choose whether learners see their incorrect answers, with the correct ones, after a quiz attempt.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_course_restart_scenario
- Start: /courses/delivery-schedules/
- Personas:
  - author | author | none | none | Course author
  - cleo | learner | claire.dubois@yourbrand.test | manual-pass-2026 | Claire Dubois  # pragma: allowlist secret
  - ivy | learner | isaac.cohen@yourbrand.test | manual-pass-2026 | Isaac Cohen  # pragma: allowlist secret
- Actors:
  1. author -> author/show-incorrect-answers-after-a-quiz.md
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## open-a-quiz-attempt

- Topic: Quizzes
- Focus: Open one of a learner's completed quiz attempts in its quick view, from the Learners page. Leaves out the attempt's paper, attempts left and moderation.
- Seed: uv run python manage.py qa_create_attempt_review_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/open-a-quiz-attempt.md
- Uses:
  - ada | navigate-to-educator-interface

## review-a-quiz-attempt

- Topic: Quizzes
- Focus: Open a learner's quiz attempt on its own page and read its result, its Summary, its Paper and the version line above each question. Leaves out extra attempts and moderated attempts.
- Seed: uv run python manage.py qa_create_attempt_review_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/review-a-quiz-attempt.md
- Uses:
  - ada | open-a-quiz-attempt
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## moderate-a-quiz-mark

- Topic: Quizzes
- Focus: Award the mark for one question in a learner's failed quiz attempt, reverse it, and read the question's mark history.
- Seed: uv run python manage.py qa_create_mark_moderation_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - mo | educator | moses.banda@yourbrand.test | manual-pass-2026 | Moses Banda  # pragma: allowlist secret
- Actors:
  1. mo -> educator/moderate-a-quiz-mark.md
- Uses:
  - mo | open-a-quiz-attempt
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## give-extra-attempts

- Topic: Quizzes
- Focus: Give a learner extra attempts at a quiz with an attempt limit, let a waiting learner start now, and revoke unused extra attempts.
- Seed: uv run python manage.py qa_create_extra_attempts_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/give-extra-quiz-attempts.md
- Uses:
  - ada | open-a-quiz-attempt
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## question-bank-access

- Topic: Quizzes
- Focus: Give a staff member the Question bank viewer role, then, as that staff member, preview a quiz's questions. Leaves out finding the record of those views in the Audit log.
- Seed: uv run python manage.py qa_create_course_content_preview; uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/organisations/your-brand/learners
- Personas:
  - nina | educator | nadia.hassan@yourbrand.test | manual-pass-2026 | Nadia Hassan  # pragma: allowlist secret
  - hal | educator | hannah.weber@yourbrand.test | manual-pass-2026 | Hannah Weber  # pragma: allowlist secret
- Actors:
  1. nina -> educator/give-access-to-quiz-questions.md
  2. hal -> educator/view-quiz-questions.md
- Uses:
  - nina | navigate-to-educator-interface
  - hal | view-course-content
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## inactivity-auto-exit

- Topic: Presence and inactivity
- Focus: Set an inactivity rule, stay active on a page that has one, and read a learner's automatic exits on their course page; what a rule does to a quiz attempt is only linked, to the quiz disturbance pages.
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --email-a aisha.khan@yourbrand.test --extra-course-slug loading-dock-safety
- Start: /courses/loading-dock-safety/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | aisha.khan@yourbrand.test | manual-pass-2026 | Aisha Khan  # pragma: allowlist secret
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. author -> author/set-an-inactivity-rule.md
  2. ana -> learner/stay-active-on-a-timed-page.md
  3. ada -> educator/review-automatic-exits.md
- Uses:
  - ana | open-a-course
  - ada | follow-a-learners-progress
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-disturbance

- Topic: Presence and inactivity
- Focus: Choose what happens to a quiz attempt the learner leaves, leave such a quiz as a learner, and read why a learner's attempt ended; giving extra attempts is left out.
- Seed: uv run python manage.py qa_create_disturbance_quizzes; uv run python manage.py qa_create_fresh_course_learners DemoDev --email david.botha@yourbrand.test --course-slug timed-quiz-practice
- Start: /courses/timed-quiz-practice/
- Personas:
  - author | author | none | none | Course author
  - dee | learner | david.botha@yourbrand.test | manual-pass-2026 | David Botha  # pragma: allowlist secret
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. author -> author/set-quiz-disturbance.md
  2. dee -> none
  3. ada -> educator/review-a-disturbed-quiz-attempt.md
- Uses:
  - dee | open-a-course
  - ada | open-a-quiz-attempt
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## give-a-staff-role

- Topic: Users and roles
- Focus: Give a staff member one more role from the Staff page. Leaves out Question bank viewer (the give-access-to-quiz-questions page owns it).
- Seed: uv run python manage.py qa_create_course_content_preview; uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/organisations/your-brand/staff
- Personas:
  - nina | educator | nadia.hassan@yourbrand.test | manual-pass-2026 | Nadia Hassan  # pragma: allowlist secret
- Actors:
  1. nina -> educator/give-a-staff-role.md
- Uses:
  - nina | navigate-to-educator-interface
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## give-the-content-maintainer-role

- Topic: Users and roles
- Focus: Give a person the Content maintainer role and remove it again on the Site role assignments page in the Admin Panel; not what the role lets them do.
- Seed: uv run python manage.py qa_create_course_content_preview
- Start: /
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> admin/give-the-content-maintainer-role.md
- Uses:
  - ada | open-the-admin-panel
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## force-delete-a-user

- Topic: Users and roles
- Focus: Force delete a user, several users at once, or a learner in one organisation, from the admin, and read the entries it leaves in the educator interface's Audit log.
- Seed: uv run python manage.py qa_create_force_delete_users
- Start: /admin/freedom_ls_accounts/user/
- Personas:
  - sam | admin | samuel.adeyemi@yourbrand.test | manual-pass-2026 | Samuel Adeyemi  # pragma: allowlist secret
- Actors:
  1. sam -> admin/force-delete-a-user.md
- Uses:
  - sam | open-the-admin-panel
- Concepts:
  - reference/about-custom-roles.md | custom roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## deactivate-a-learner

- Topic: Learner administration
- Focus: Deactivate one learner, reactivate them, and deactivate several at once.
- Seed: uv run python manage.py qa_create_learner_administration_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/deactivate-a-learner.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-record-retention.md | how long records are kept

## restart-a-learners-course

- Topic: Learner administration
- Focus: Restart a learner's course with a reason, then read the run it closed.
- Seed: uv run python manage.py qa_create_course_restart_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/restart-a-learners-course.md
  2. ada -> educator/read-an-earlier-course-run.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## read-the-audit-log

- Topic: Audit and history
- Focus: Open the organisation's Audit log, filter it by the kind of change, and open a row to read its description and reason. Leaves out what each kind of entry records (the audit log entries concept page owns that) and learner and cohort History tabs.
- Seed: uv run python manage.py qa_create_audit_log_history; uv run python manage.py qa_create_mark_moderation_scenario; uv run python manage.py qa_create_extra_attempts_scenario
- Start: /educator/
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/read-the-audit-log.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-audit-log-entries.md | what each audit log entry records

## read-a-learners-history

- Topic: Audit and history
- Focus: Open a learner's History tab and read who changed what about them, when and why. Leaves out the organisation's Audit log and what each kind of entry records.
- Seed: uv run python manage.py qa_create_audit_log_history; uv run python manage.py qa_create_mark_moderation_scenario; uv run python manage.py qa_create_extra_attempts_scenario
- Start: /educator/
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/read-a-learners-history.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-audit-log-entries.md | what each audit log entry records

## set-a-deadline-policy

- Topic: Deadlines
- Focus: Add a deadline policy for one course and read the policy one named learner then gets; settings are named by their form labels, and pauses and extensions are left out.
- Seed: uv run python manage.py qa_create_deadlines_seed
- Start: /admin/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> admin/set-a-deadline-policy.md
- Uses:
  - ada | open-the-admin-panel

## change-a-learners-deadlines

- Topic: Deadlines
- Focus: Extend one learner's deadline, set them a different one, and revoke an extension; not pausing, and not deadlines for a cohort.
- Seed: uv run python manage.py qa_create_manual_deadline_changes
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/change-a-learners-deadlines.md
- Uses:
  - ada | follow-a-learners-progress

## pause-a-learners-course

- Topic: Deadlines
- Focus: Pause one learner's course with a resume date and resume it early; the pause starts five days before the resume step, and the pause limits are explained but not set.
- Seed: uv run python manage.py qa_create_manual_deadline_changes
- Start: /educator/organisations/your-brand/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/pause-a-learners-course.md
- Uses:
  - ada | follow-a-learners-progress

## set-deadlines-for-a-cohort

- Topic: Deadlines
- Focus: Set a cohort's deadlines on one course, extend them for the whole cohort, and extend them for selected learners.
- Seed: uv run python manage.py qa_create_manual_deadline_changes
- Start: /educator/organisations/your-brand/cohorts
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
- Actors:
  1. ada -> educator/set-deadlines-for-a-cohort.md
- Uses:
  - ada | navigate-to-educator-interface

## fix-a-learners-email

- Topic: Learner administration
- Focus: Correct the email of a learner who has not set up their account yet, and know who to ask when you can't; not changing their name.
- Seed: uv run python manage.py qa_create_learner_administration_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - oliver | educator | oliver.grant@yourbrand.test | manual-pass-2026 | Oliver Grant  # pragma: allowlist secret
- Actors:
  1. oliver -> educator/fix-a-learners-email.md
- Uses:
  - oliver | navigate-to-educator-interface
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## change-a-learners-or-cohorts-name

- Topic: Learner administration
- Focus: Change a learner's name or a cohort's name with Edit beside it; not changing an email.
- Seed: uv run python manage.py qa_create_learner_administration_scenario
- Start: /educator/organisations/your-brand/learners
- Personas:
  - oliver | educator | oliver.grant@yourbrand.test | manual-pass-2026 | Oliver Grant  # pragma: allowlist secret
- Actors:
  1. oliver -> educator/change-a-learners-or-cohorts-name.md
- Uses:
  - oliver | navigate-to-educator-interface
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## public-profile-settings

- Topic: Public profile
- Focus: Turn public profiles on for a site and name them, then change either setting later; not how a learner fills in or shares a page.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email refilwe.maseko@yourbrand.test --course-slug warehouse-induction; uv run python manage.py shell -c "from freedom_ls.public_profiles.models import SitePublicProfileConfig; SitePublicProfileConfig.objects.filter(site__name='DemoDev').delete()"
- Start: /admin/freedom_ls_public_profiles/sitepublicprofileconfig/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | Amara Okafor  # pragma: allowlist secret
  - refilwe | learner | refilwe.maseko@yourbrand.test | manual-pass-2026 | Refilwe Maseko  # pragma: allowlist secret
- Actors:
  1. ada -> admin/turn-on-public-profiles.md
  2. refilwe -> none
- Uses:
  - ada | open-the-admin-panel

The run leaves the site's public profiles on under the example name. The seed of
`publish-a-public-profile` puts the default name back.

## publish-a-public-profile

- Topic: Public profile
- Focus: Fill in your public profile, preview the page, switch it on and copy its link, then change the link or switch the page off; not adding a name or profile picture in Personal details.
- Seed: uv run python manage.py qa_create_seeded_courses; uv run python manage.py qa_create_fresh_course_learners DemoDev --email refilwe.maseko@yourbrand.test --course-slug warehouse-induction; uv run python manage.py qa_create_manual_public_profile DemoDev --email refilwe.maseko@yourbrand.test
- Start: /accounts/profile/public-profile
- Personas:
  - refilwe | learner | refilwe.maseko@yourbrand.test | manual-pass-2026 | Refilwe Maseko  # pragma: allowlist secret
- Actors:
  1. refilwe -> learner/publish-a-public-profile.md
