# Flow map (shape defined in claude_plugins/user-docs/resources/flow_map.md)

## create-an-account

- Topic: Signing in
- Seed: uv run python manage.py shell -c "from freedom_ls.accounts.models import User; User.objects.filter(email='qa-signup@example.com').delete()"
- Start: /accounts/signup/
- Personas:
  - sam | learner | qa-signup@example.com | Learning-path-2026 | Sam Signup  # pragma: allowlist secret
- Actors:
  1. sam -> learner/create-an-account.md
- Concepts:
  - reference/about-sign-in-and-passwords.md | sign-in, passwords and the lockout

## reset-a-password

- Topic: Signing in
- Seed: uv run python manage.py qa_create_fresh_course_learners DemoDev --email qa-reset@example.com --course-slug functionality-demo-course-parts
- Start: /accounts/login/
- Personas:
  - rory | learner | qa-reset@example.com | testpass123 | QA qa-reset  # pragma: allowlist secret
- Actors:
  1. rory -> learner/reset-a-password.md
- Concepts:
  - reference/about-sign-in-and-passwords.md | sign-in, passwords and the lockout

## navigate-to-educator-interface

- Topic: Getting around
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /
- Personas:
  - eve | educator | edu@qa.test | edu@qa.test | Eve Educator  # pragma: allowlist secret
- Actors:
  1. eve -> educator/navigate-to-the-educator-interface.md

## open-the-admin-panel

- Topic: Getting around
- Seed: none
- Start: /
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> admin/open-the-admin-panel.md

## open-a-course

- Topic: Getting around
- Seed: uv run python manage.py qa_create_report_cohort --cohort-name "QA Report Standard Cohort" --num-learners 9 --course-slug qa-report-medium-course --num-flagged 3
- Start: /
- Personas:
  - learner | learner | demodev_s1@email.com | demodev_s1@email.com | DemoDev Learner One  # pragma: allowlist secret
- Actors:
  1. learner -> learner/open-a-course.md

## open-a-cohort-report

- Topic: Getting around
- Seed: uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/cohorts
- Personas:
  - nina | educator | qa.nonholder@qa.test | testpass123 | QA Non-holder  # pragma: allowlist secret
- Actors:
  1. nina -> educator/open-a-cohort-report.md
- Uses:
  - nina | navigate-to-educator-interface

## continue-a-course

- Topic: Courses and content
- Seed: uv run python manage.py qa_create_fresh_course_learners DemoDev --email qa-continue@example.com --course-slug functionality-demo-course-parts
- Start: /courses/functionality-demo-course-parts/
- Personas:
  - learner | learner | qa-continue@example.com | testpass123 | QA qa-continue  # pragma: allowlist secret
- Actors:
  1. learner -> learner/continue-a-course.md
- Uses:
  - learner | open-a-course

## view-course-content

- Topic: Courses and content
- Seed: uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/courses
- Personas:
  - nina | educator | qa.nonholder@qa.test | testpass123 | QA Non-holder  # pragma: allowlist secret
- Actors:
  1. nina -> educator/view-course-content.md
- Uses:
  - nina | navigate-to-educator-interface

## add-media-to-a-topic

- Topic: Courses and content
- Seed: uv run python manage.py qa_create_fresh_course_learners DemoDev --email qa-media@example.com --course-slug content-widgets-demo-reference --course-slug functionality-demo-show-end-with-topic
- Start: /courses/content-widgets-demo-reference/2/
- Personas:
  - author | author | none | none | Course author
  - mia | learner | qa-media@example.com | testpass123 | QA qa-media  # pragma: allowlist secret
- Actors:
  1. author -> author/add-media-to-a-topic.md
- Concepts:
  - reference/about-loading-course-content.md | how course files are loaded

## message-a-learner

- Topic: Messaging
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/learners
- Personas:
  - eve | educator | edu@qa.test | edu@qa.test | Eve Educator  # pragma: allowlist secret
  - lena | learner | l1@qa.test | l1@qa.test | Lena Learner  # pragma: allowlist secret
- Actors:
  1. eve -> educator/message-a-learner.md
  2. lena -> learner/reply-to-a-message.md
- Uses:
  - eve | navigate-to-educator-interface

## configure-messaging

- Topic: Messaging
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /admin/freedom_ls_messaging_policy/sitemessagingconfig/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
  - lena | learner | l1@qa.test | l1@qa.test | Lena Learner  # pragma: allowlist secret
- Actors:
  1. ada -> admin/choose-who-learners-can-message.md
  2. lena -> learner/start-a-conversation.md
- Uses:
  - ada | open-the-admin-panel
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## read-a-learners-conversations

- Topic: Messaging
- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/learners
- Personas:
  - orla | educator | org.admin@qa.test | org.admin@qa.test | Orla Admin  # pragma: allowlist secret
- Actors:
  1. orla -> educator/read-a-learners-conversations.md
- Uses:
  - orla | navigate-to-educator-interface

## resume-a-form

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_fresh_course_learners DemoDev --email qa-resume@example.com --course-slug functionality-demo-shuffled-quiz
- Start: /courses/functionality-demo-shuffled-quiz/
- Personas:
  - rae | learner | qa-resume@example.com | testpass123 | QA qa-resume  # pragma: allowlist secret
- Actors:
  1. rae -> learner/resume-a-form.md
- Uses:
  - rae | open-a-course

## shuffle-a-quiz

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-shuffled-quiz
- Start: /courses/functionality-demo-shuffled-quiz/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | qa-decl-a@example.com | testpass123 | QA Declaration A  # pragma: allowlist secret
- Actors:
  1. author -> author/shuffle-a-quiz.md
  2. ana -> learner/take-a-shuffled-quiz.md
- Uses:
  - ana | open-a-course
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## draw-quiz-questions

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-question-pools
- Start: /courses/functionality-demo-question-pools/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | qa-decl-a@example.com | testpass123 | QA Declaration A  # pragma: allowlist secret
- Actors:
  1. author -> author/draw-quiz-questions-from-a-pool.md
  2. ana -> learner/take-a-quiz-with-a-question-pool.md
- Uses:
  - ana | open-a-course
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-declaration

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario
- Start: /courses/functionality-demo-quiz-declaration/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | qa-decl-a@example.com | testpass123 | QA Declaration A  # pragma: allowlist secret
- Actors:
  1. author -> author/require-a-quiz-declaration.md
  2. ana -> learner/sign-a-quiz-declaration.md
- Uses:
  - ana | open-a-course
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-time-limit

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-timed-quiz
- Start: /courses/functionality-demo-timed-quiz/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | qa-decl-a@example.com | testpass123 | QA Declaration A  # pragma: allowlist secret
- Actors:
  1. author -> author/set-a-quiz-time-limit.md
  2. ana -> learner/take-a-timed-quiz.md
- Uses:
  - ana | open-a-course

## quiz-pass-mark

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_multiselect_quiz_scoring
- Start: /courses/qa-question-types-course/1/complete
- Personas:
  - author | author | none | none | Course author
  - quinn | learner | demodev_quizqa_pass@email.com | demodev_quizqa_pass@email.com | QA Quiz Pass  # pragma: allowlist secret
  - fran | learner | demodev_quizqa_fail@email.com | demodev_quizqa_fail@email.com | QA Quiz Fail  # pragma: allowlist secret
- Actors:
  1. author -> author/set-a-quiz-pass-mark.md

## quiz-attempt-limits

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-show-end-with-quiz
- Start: /courses/functionality-demo-show-end-with-quiz/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | qa-decl-a@example.com | testpass123 | QA Declaration A  # pragma: allowlist secret
- Actors:
  1. author -> author/limit-quiz-attempts.md
  2. ana -> learner/retake-a-quiz.md
- Uses:
  - ana | open-a-course

## open-a-quiz-attempt

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_attempt_review_scenario
- Start: /educator/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/open-a-quiz-attempt.md
- Uses:
  - ada | navigate-to-educator-interface

## inactivity-auto-exit

- Topic: Presence and inactivity
- Seed: uv run python manage.py qa_create_quiz_declaration_scenario --extra-course-slug functionality-demo-presence-rule
- Start: /courses/functionality-demo-presence-rule/
- Personas:
  - author | author | none | none | Course author
  - ana | learner | qa-decl-a@example.com | testpass123 | QA Declaration A  # pragma: allowlist secret
  - ada | admin | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. author -> author/set-an-inactivity-rule.md
  2. ana -> learner/stay-active-on-a-timed-page.md
  3. ada -> admin/review-automatic-exits.md
- Uses:
  - ana | open-a-course
  - ada | open-the-admin-panel
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-disturbance

- Topic: Presence and inactivity
- Seed: uv run python manage.py qa_create_disturbance_quizzes
- Start: /courses/qa-disturbance-quizzes/
- Personas:
  - author | author | none | none | Course author
  - dee | learner | demodev@email.com | demodev@email.com | DemoDev learner  # pragma: allowlist secret
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. author -> author/set-quiz-disturbance.md
  2. dee -> learner/leave-a-timed-quiz.md
  3. ada -> educator/review-a-disturbed-quiz-attempt.md
- Uses:
  - dee | open-a-course
  - ada | open-a-quiz-attempt
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## review-a-quiz-attempt

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_attempt_review_scenario
- Start: /educator/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/review-a-quiz-attempt.md
- Uses:
  - ada | open-a-quiz-attempt
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## give-a-staff-role

- Topic: Users and roles
- Seed: uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/staff
- Personas:
  - nina | educator | qa.nonholder@qa.test | testpass123 | QA Non-holder  # pragma: allowlist secret
- Actors:
  1. nina -> educator/give-a-staff-role.md
- Uses:
  - nina | navigate-to-educator-interface
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles

## question-bank-access

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_question_access_scenario --organisation-slug your-brand
- Start: /educator/learners
- Personas:
  - nina | educator | qa.nonholder@qa.test | testpass123 | QA Non-holder  # pragma: allowlist secret
  - hal | educator | qa.holder@qa.test | testpass123 | QA Holder  # pragma: allowlist secret
- Actors:
  1. nina -> educator/give-access-to-quiz-questions.md
  2. hal -> educator/view-quiz-questions.md
- Uses:
  - nina | navigate-to-educator-interface
  - hal | view-course-content
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## moderate-a-quiz-mark

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_mark_moderation_scenario
- Start: /educator/learners
- Personas:
  - mo | educator | qa-mark-moderator@example.com | qa-mark-moderator@example.com | Mo Moderator  # pragma: allowlist secret
- Actors:
  1. mo -> educator/moderate-a-quiz-mark.md
- Uses:
  - mo | open-a-quiz-attempt
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## give-extra-attempts

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_extra_attempts_scenario
- Start: /educator/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/give-extra-quiz-attempts.md
- Uses:
  - ada | open-a-quiz-attempt
- Concepts:
  - reference/about-educator-roles.md | educator roles | Users and roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## force-delete-a-user

- Topic: Users and roles
- Seed: uv run python manage.py qa_create_force_delete_users
- Start: /admin/freedom_ls_accounts/user/
- Personas:
  - sam | admin | qa_fd_super@email.com | qa_fd_super@email.com | QA Force-delete Superuser  # pragma: allowlist secret
- Actors:
  1. sam -> admin/force-delete-a-user.md
- Uses:
  - sam | open-the-admin-panel
- Concepts:
  - reference/about-custom-roles.md | custom roles
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## retire-content

- Topic: Courses and content
- Seed: uv run python manage.py qa_create_retire_walkthrough_scenario
- Start: /educator/learners
- Personas:
  - author | author | none | none | Course author
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. author -> author/retire-course-content.md
  2. ada -> educator/spot-retired-content.md
- Uses:
  - ada | open-a-cohort-report
- Concepts:
  - reference/about-content-ids.md | why content keeps an id
  - reference/about-loading-course-content.md | how content is loaded

## read-the-audit-log-and-history

- Topic: Audit and history
- Seed: uv run python manage.py qa_create_audit_log_history; uv run python manage.py qa_create_mark_moderation_scenario; uv run python manage.py qa_create_extra_attempts_scenario
- Start: /educator/
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/read-the-audit-log-and-history.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-audit-log-entries.md | what each audit log entry records

## follow-a-learners-progress

- Topic: Learner progress
- Seed: uv run python manage.py qa_create_report_cohort --cohort-name "QA Report Standard Cohort" --num-learners 9 --course-slug qa-report-medium-course --num-flagged 3
- Start: /educator/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/follow-a-learners-progress.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-learner-progress-and-at-risk-flags.md | how progress, status and at-risk flags are worked out

## deactivate-a-learner

- Topic: Learner administration
- Seed: uv run python manage.py qa_create_learner_administration_scenario
- Start: /educator/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/deactivate-a-learner.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-record-retention.md | how long records are kept

## restart-a-learners-course

- Topic: Learner administration
- Seed: uv run python manage.py qa_create_course_restart_scenario
- Start: /educator/learners
- Personas:
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> educator/restart-a-learners-course.md
  2. ada -> educator/read-an-earlier-course-run.md
- Uses:
  - ada | navigate-to-educator-interface
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## quiz-show-incorrect

- Topic: Quizzes
- Seed: uv run python manage.py qa_create_course_restart_scenario
- Start: /courses/functionality-demo-show-end-with-quiz/
- Personas:
  - author | author | none | none | Course author
  - cleo | learner | qa-restart-c@example.com | qa-password-123 | Cleo Restart  # pragma: allowlist secret
  - ivy | learner | qa-restart-i@example.com | qa-password-123 | Ivy Restart  # pragma: allowlist secret
- Actors:
  1. author -> author/show-incorrect-answers-after-a-quiz.md
- Concepts:
  - reference/about-quiz-attempt-records.md | what a quiz attempt keeps

## minimum-learning-time

- Topic: Courses and content
- Seed: uv run python manage.py qa_create_fresh_course_learners DemoDev --email qa-learning-time@example.com --course-slug functionality-demo-minimum-learning-time
- Start: /courses/functionality-demo-minimum-learning-time/
- Personas:
  - author | author | none | none | Course author
  - mina | learner | qa-learning-time@example.com | testpass123 | QA qa-learning-time  # pragma: allowlist secret
  - ada | educator | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. author -> author/set-a-minimum-learning-time.md
  2. mina -> learner/meet-a-minimum-learning-time.md
  3. ada -> educator/see-a-learners-learning-time.md
- Uses:
  - mina | open-a-course
  - ada | navigate-to-educator-interface

## set-a-deadline-policy

- Topic: Deadlines
- Seed: uv run python manage.py qa_create_deadlines_seed
- Start: /admin/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
- Actors:
  1. ada -> admin/set-a-deadline-policy.md
- Uses:
  - ada | open-the-admin-panel

## read-a-course-details-page

- Topic: Courses and content
- Seed: uv run python manage.py qa_create_fresh_course_learners DemoDev --email qa-course-details@example.com --course-slug standard-markdown-demo-finance --course-slug functionality-demo-reference-material
- Start: /
- Personas:
  - learner | learner | qa-course-details@example.com | testpass123 | QA qa-course-details  # pragma: allowlist secret
- Actors:
  1. learner -> learner/read-a-course-details-page.md
