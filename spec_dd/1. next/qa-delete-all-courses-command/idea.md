# Idea: a QA command that deletes every course and its content

## What

A `qa_*` management command in `qa_helpers` that deletes every course on every site together with
its whole content tree: course parts, topics, activities, forms and anything else placed in a
collection. It first deletes what points at that content through `PROTECT` foreign keys (learner
progress, course registrations, the topic and course-part links a form question tests, and the
question versions pinned to answers), so the delete never stops partway. It takes `--dry-run` to
report what would go, `--noinput` to skip the confirmation, and `--orphans` to also remove course
parts, topics and activities that no course places any more.

## Why

QA of a content load, a course import or the content loader itself needs a database with no
courses in it. `dev_tools` has `danger_clear_all_course_progress` and `danger_content_delete`, and
`qa_helpers` has per-scenario reset commands, but nothing removes courses and their content on
every site while leaving users, sites and organisations in place. Today a QA run on a concrete
project starts from a hand-cleaned database. The command reads only FLS models, so every concrete
project can use it, and it is testable with FLS's own factories.

## Reference implementation

First-Class-LMS (`/home/sheena/workspace/first_class/First-Class-LMS.git/main`):

- `apps/qa_helpers/management/commands/qa_delete_all_courses.py`
- `apps/qa_helpers/tests/test_qa_delete_all_courses.py`

The project would delete its copy once FLS ships the command.

## Settled

- It lives in `qa_helpers`, beside the other `qa_*` commands.
- Question versions refuse an ORM delete, so the command removes them with
  `delete_question_versions` after the answers pinned to them are gone and before the forms. The
  reference implementation does this.
