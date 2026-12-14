"""Record backdated completions on a chosen CourseProgress of an already-retired course.

Run: uv run python manage.py shell < this_file (edit the constants first).

A retired course's children are retired too, so completable_items() is empty and any
recalculation writes 0%. This briefly clears retired_at on the course's children (topics,
forms and each form's pages/contents/questions/options), runs qa_set_item_completion
against the named record, restores every retired_at to its exact old value, then sends
course_retirement_changed as content_save does. The Course row itself stays retired.
"""

from django.core.management import call_command
from django.db.models import Model

from freedom_ls.content_engine.models import Course
from freedom_ls.content_engine.signals import course_retirement_changed
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    QuestionOption,
)
from freedom_ls.learner_progress.models import CourseProgress

COURSE_PK = "3ff21a03-9d76-4700-bac9-46401a4429d2"
RECORD_PK = "43434220-1c59-4b73-88fd-4e8107e097c1"
LEARNER = "qa.retire.a@example.com"
ITEMS = ["Content title 1", "Callouts", "Course Feedback Survey"]
COMPLETED_AT = "2026-12-12T09:00:00+00:00"
SITE = "DemoDev"

course = Course._base_manager.get(pk=COURSE_PK)
print("Course", course.pk, course, "retired_at", course.retired_at)  # noqa: T201
items = course.viewable_collection_items(include_retired=True)
children = [item.child for item in items]
form_pks = [c.pk for c in children if isinstance(c, Form)]
rows: list[Model] = list(children)
rows += list(FormPage._base_manager.filter(form_id__in=form_pks))
rows += list(FormContent._base_manager.filter(form_page__form_id__in=form_pks))
rows += list(FormQuestion._base_manager.filter(form_page__form_id__in=form_pks))
rows += list(
    QuestionOption._base_manager.filter(question__form_page__form_id__in=form_pks)
)
snapshot = [(type(r), r.pk, r.retired_at) for r in rows]
print(f"Un-retiring {len(snapshot)} rows temporarily")  # noqa: T201
try:
    for model, pk, _old in snapshot:
        model._base_manager.filter(pk=pk).update(retired_at=None)
    call_command(
        "qa_set_item_completion",
        "--learner",
        LEARNER,
        "--course-slug",
        course.slug,
        *[arg for title in ITEMS for arg in ("--item", title)],
        "--action",
        "complete",
        "--completed-at",
        COMPLETED_AT,
        "--course-progress",
        RECORD_PK,
        "--site-name",
        SITE,
    )
finally:
    for model, pk, old in snapshot:
        model._base_manager.filter(pk=pk).update(retired_at=old)
    print("Restored retired_at on", len(snapshot), "rows")  # noqa: T201

course = Course._base_manager.get(pk=COURSE_PK)
course_retirement_changed.send(sender=Course, site=course.site, course=course)
print("Sent course_retirement_changed; course retired_at", course.retired_at)  # noqa: T201
record = CourseProgress._base_manager.get(pk=RECORD_PK)
print(  # noqa: T201
    "Record",
    record.pk,
    record.progress_percentage,
    "% completed_time",
    record.completed_time,
)
