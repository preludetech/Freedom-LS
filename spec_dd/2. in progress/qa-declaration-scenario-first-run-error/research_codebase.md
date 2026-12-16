# Research: codebase (qa-declaration-scenario-first-run-error)

Note: this worker had no shell, so `git show 70d2a06a9` was not run. The fix is read from the current `_register`, and the commit's own tests are inferred from the current test files.

## 1. The command

`freedom_ls/qa_helpers/management/commands/qa_create_quiz_declaration_scenario.py`, a `djclick` command (`command`, line 179).

Arguments:
- Positional site name, from `@seed_site_name_argument()` (`freedom_ls/qa_helpers/seed_defaults.py`), passed to `_get_site`. Tests pass `"DemoDev"`.
- `--email-a`, `--email-b`, `--email-c` default to `qa-decl-{a,b,c}@example.com`.
- `--extra-course-slug`, multiple, default `("functionality-demo-shuffled-quiz",)`.
- `--password`, default `DEV_PASSWORD`.

Must already exist (all via `_get_course(site, slug)`, which fails if the course is missing):
- Course `COURSE_SLUG = "functionality-demo-quiz-declaration"`.
- Every `--extra-course-slug` course.
- In the main course, via `_items(course, (...))`: a topic titled `TOPIC_TITLE = "The Sun and the Moon"`, and two quizzes titled `OWN_DECLARATION_QUIZ = "Quiz with its own declaration"` and `DEFAULT_DECLARATION_QUIZ = "Quiz with the default declaration"`.
- The quizzes need choice questions with correct and wrong options, because `_answer` uses `form_questions` and `question.options`.
- The quizzes need `requires_declaration` set, for `effective_declaration_text()`.

What it does:
- `_ensure_user`, imported from `qa_create_fresh_course_learners`, makes each learner.
- `_register(user, course, site)`, imported from `qa_create_dashboard_paging_fixtures`, registers each learner and returns the `CourseProgress` record via `ensure_course_progress_record`.
- `_clear_form_progress` deletes their `FormProgress` rows.
- Learner A is registered on the course plus all extras, with leading topics completed (`_complete_leading_topics`).
- Learner B has the topic completed and an open sitting (`get_or_create_incomplete`).
- Learner C has a passed signed sitting and a failed signed sitting (`_completed_signed_sitting`, which calls `start_attempt` with a `FormDeclaration`, `_answer` and `sitting.complete()`).

Only the extra-course path registers learner A on more than one course, which is where `--extra-course-slug` matters. `_register` runs once per course per learner.

## 2. Existing test file

`freedom_ls/qa_helpers/tests/management/commands/test_qa_create_quiz_declaration_scenario.py` (123 lines).

- Module header: `pytest.skip` if `freedom_ls.qa_helpers` is not in `INSTALLED_APPS`, and `pytestmark = pytest.mark.dev_tooling`.
- Fixture `qa_site(mock_site_context)` sets `Site.objects.get_current().name = "DemoDev"` and saves it.
- Helpers:
  - `_quiz(title)` makes a `FormFactory` quiz (`FormStrategy.QUIZ`, `quiz_pass_percentage=50`, `requires_declaration=True`) with one page and two questions, each with a correct and a wrong option.
  - `_course()` makes `CourseFactory(slug=COURSE_SLUG)` with a topic titled `TOPIC_TITLE` and the two quizzes as `ContentCollectionItemFactory` items.
  - `_run()` calls `call_command("qa_create_quiz_declaration_scenario", "DemoDev", "--email-a", "qa-a@example.com", "--email-b", "qa-b@example.com", "--email-c", "qa-c@example.com", "--extra-course-slug", COURSE_SLUG)`. The extra course is the same course as the main one.
- Only test: `test_rerun_resets_scenario_sittings_and_spares_other_learners`, marked plain `@pytest.mark.django_db`.
  - It builds the course, adds a bystander `CourseProgressFactory` with a `FormProgress`, calls `_run()` twice, then asserts on the end state.
  - A has no FormProgress. B has one open sitting with no declaration. C has 2 sittings, the failed one completed with a `FormDeclaration`. The bystander still has 1 row.

Not asserted:
- No log or traceback assertion at all.
- No transaction-based run, so on-commit hooks never fire there.
- The test is not "first run on an empty database": it adds a bystander, and the course content is built by hand.
- Nothing checks that run 1 alone completes without a traceback. Run 2 is only exercised through the end-state assertions.
- A distinct extra course is not used. The extra slug is the main course.

## 3. The pattern to copy

`freedom_ls/qa_helpers/tests/management/commands/test_qa_create_fresh_course_learners.py`, quoted in full where it matters:

```python
import logging
...
# transaction=True so commit hooks run inside the command, as they do on a real database.
pytestmark = [
    pytest.mark.dev_tooling,
    pytest.mark.django_db(transaction=True),
]

EMAIL = "qa-first-run@example.com"

@pytest.fixture
def qa_site(mock_site_context: object) -> Site:
    site: Site = Site.objects.get_current()
    site.name = "DemoDev"
    site.save()
    return site

def _course_with_quiz() -> tuple[Course, Form]:
    course = cast(Course, CourseFactory())
    quiz = cast(Form, FormFactory(strategy=FormStrategy.QUIZ))
    ContentCollectionItemFactory(collection_object=course, child_object=quiz)
    return course, quiz

def _run(course: Course) -> None:
    call_command("qa_create_fresh_course_learners", "DemoDev",
                 "--email", EMAIL, "--course-slug", course.slug)

def test_first_run_for_a_new_email_registers_the_learner_without_a_stray_traceback(
    qa_site: Site, caplog: pytest.LogCaptureFixture
) -> None:
    course, quiz = _course_with_quiz()

    with caplog.at_level(logging.DEBUG):
        _run(course)

    _assert_learner_ready(course, quiz)
    assert [r.getMessage() for r in caplog.records if r.exc_info] == []

def test_second_run_leaves_the_same_state(qa_site: Site) -> None:
    course, quiz = _course_with_quiz()
    _run(course)
    _run(course)
    _assert_learner_ready(course, quiz)
```

- Log capture: the `caplog` fixture, `caplog.at_level(logging.DEBUG)` with no logger name (root).
- The assertion is that no record has `exc_info`.
- It uses `@pytest.mark.django_db(transaction=True)` module-wide. It does not use `django_capture_on_commit_callbacks`.
- `_assert_learner_ready` checks the user is active, the primary email is verified, there is exactly one `LearnerCourseRegistration._base_manager` row, and no `FormProgress`.

## 4. `_register` and the mechanism

Current code, `qa_create_dashboard_paging_fixtures.py` line 356:

```python
def _register(user: User, course: Course, site: Site) -> CourseProgress:
    """Register the learner individually and return their progress record."""
    learner = _learner_for(user, site)
    # Not get_or_create: its create runs inside an `except DoesNotExist` block, so the
    # on-commit hooks of the new registration fire there and every log record they emit
    # (the webhook task's, for one) carries that DoesNotExist traceback.
    registration = LearnerCourseRegistration.objects.filter(
        superseded_at__isnull=True, learner=learner, course=course, site=site
    ).first()
    if registration is None:
        registration = LearnerCourseRegistration.objects.create(
            learner=learner, course=course, site=site, is_active=True)
    if not registration.is_active:
        registration.is_active = True
        registration.save(update_fields=["is_active"])
    return ensure_course_progress_record(learner, course, registration)
```

Mechanism (taken from the code comment and the idea's own account, not run):
- Django's `get_or_create` runs `create` inside `except self.model.DoesNotExist`.
- Creating a `LearnerCourseRegistration` fires on-commit hooks. They include `fire_webhook_event_on_commit` (`freedom_ls/learner_management/utils.py` line 145, `transaction.on_commit(lambda: fire_webhook_event(...))`) and the `learner_progress/signals.py` on_commit receivers.
- Outside an atomic block, which is the case in a management command in autocommit mode, `on_commit` runs the hook immediately. The hook therefore runs inside the `except DoesNotExist` handler.
- `fire_webhook_event_for_site` (`freedom_ls/webhooks/events.py` line 30) creates a `WebhookEvent` and enqueues `_dispatch_event_task` through `default_task_backend`. Log records emitted while handling that exception are caught with the `DoesNotExist` context.
- `webhooks/` has no logger of its own, so the emitting logger is the tasks backend or another module. The exact logger name is not proven, and the spec's implementer should confirm it by running the pre-fix code.

## 5. Does the test see it?

Only if on-commit hooks fire.
- Under plain `@pytest.mark.django_db` the test runs inside an outer atomic block, so `on_commit` callbacks are held and never run unless `django_capture_on_commit_callbacks(execute=True)` is used.
- The existing declaration test uses plain `django_db` and so cannot see the traceback.
- The fresh-course-learners test relies on `@pytest.mark.django_db(transaction=True)`: no outer transaction, so hooks fire immediately inside the command, as on a real database.
- The new test must use `transaction=True`, like that module, to fail on the pre-fix code.
- The pre-fix `get_or_create` could be put back temporarily to confirm the new test fails (red/green).
- One caveat: the pattern asserts `r.exc_info` is empty. `LogRecord.exc_info` is only set if the handler call passes it, or if something in the test or logging config attaches `sys.exc_info()`. The `_register` comment says the records "carry that DoesNotExist traceback". That claim is not proven here, so verify it by running the test against the pre-fix `get_or_create`.

## 6. Conventions

From `claude_plugins/fls-dev/skills/testing/SKILL.md`; the `ds` skill exists at `/home/sheena/workspace/control_plane_plugins/plugins/django-stack/skills/testing/SKILL.md` but was not read in detail.
- Tests live at `freedom_ls/<app>/tests/` and mirror the module (here `tests/management/commands/test_<command>.py`). Every new test directory needs an `__init__.py`, and none is needed here.
- Any test touching a site-aware model must take `mock_site_context`, and the existing `qa_site` fixture does that.
- QA seeder tests carry `pytest.mark.dev_tooling`. The default `uv run pytest` excludes them, and test tiers and CI include them.
- AAA structure, factories only, type hints required, and no `type: ignore`.
- Reuse the module's `_course()` and `_run()`. If the new test needs `transaction=True`, put it in a separate module or mark just that test. Marking the whole file `transaction=True` would slow the existing rerun test and change its isolation.

## 7. Conflicts and cautions

- No code changes are needed, only a test.
- `transaction=True` tests truncate the database after each test. Site and `mock_site_context` state must be set up inside the test through `qa_site`. The existing fresh-course-learners module already does this.
- The new test must use distinct emails, or a fresh database, so learners A, B and C are genuinely new (first run). The existing helper's `_run()` emails are fine because nothing creates them beforehand. The main change is to drop the bystander and to use an extra course distinct from `COURSE_SLUG` if mirroring the original report (`functionality-demo-presence-rule`). `_get_course` needs that second course built by `CourseFactory(slug=...)`.
- `--dist loadfile` keeps a module on one worker, so a `transaction=True` test in the same file as other tests is fine.
- Beware the module-level `pytestmark = pytest.mark.dev_tooling`. A per-test `@pytest.mark.django_db(transaction=True)` overrides plain `django_db` from a test-level marker as expected.

status: ok
