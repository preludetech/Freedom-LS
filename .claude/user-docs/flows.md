# Flow map (shape defined in claude_plugins/user-docs/resources/flow_map.md)

## continue-a-course

- Seed: uv run python manage.py qa_create_course_player_learner
- Start: /courses/functionality-demo-course-parts/
- Personas:
  - learner | learner | demodev_s1@email.com | demodev_s1@email.com | DemoDev Learner One  # pragma: allowlist secret
- Actors:
  1. learner -> learner/continue-a-course.md

## message-a-learner

- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/learners
- Personas:
  - eve | educator | edu@qa.test | edu@qa.test | Eve Educator  # pragma: allowlist secret
  - lena | learner | l1@qa.test | l1@qa.test | Lena Learner  # pragma: allowlist secret
- Actors:
  1. eve -> educator/message-a-learner.md
  2. lena -> learner/reply-to-a-message.md

## configure-messaging

- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /admin/freedom_ls_messaging_policy/sitemessagingconfig/
- Personas:
  - ada | admin | demodev@email.com | demodev@email.com | DemoDev Admin  # pragma: allowlist secret
  - lena | learner | l1@qa.test | l1@qa.test | Lena Learner  # pragma: allowlist secret
- Actors:
  1. ada -> admin/choose-who-learners-can-message.md
  2. lena -> learner/start-a-conversation.md
- Concepts:
  - reference/about-educator-roles.md | educator roles

## read-a-learners-conversations

- Seed: uv run python manage.py qa_create_direct_messaging_scenario
- Start: /educator/learners
- Personas:
  - orla | educator | org.admin@qa.test | org.admin@qa.test | Orla Admin  # pragma: allowlist secret
- Actors:
  1. orla -> educator/read-a-learners-conversations.md
