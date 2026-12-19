"""Check that the people, cohorts and organisations a seed creates read as real ones."""

from __future__ import annotations

import re
from collections.abc import Iterable

from freedom_ls.accounts.models import User
from freedom_ls.content_engine.models import Course, Topic
from freedom_ls.form_engine.models import Form, FormQuestion
from freedom_ls.learner_management.models import Cohort
from freedom_ls.organisations.models import Organisation

TEST_DATA_PATTERN = re.compile(r"QA|qa\.test|qa_|qa-")


def identities_that_read_as_test_data(
    users: Iterable[User],
    cohorts: Iterable[Cohort] = (),
    organisations: Iterable[Organisation] = (),
    courses: Iterable[Course] = (),
    topics: Iterable[Topic] = (),
    forms: Iterable[Form] = (),
    form_questions: Iterable[FormQuestion] = (),
) -> list[str]:
    """Names and emails a seed created that read as test data. Empty when it made none."""
    texts = [
        text
        for user in users
        for text in (
            user.email,
            user.first_name,
            user.last_name,
            f"{user.first_name} {user.last_name}",
        )
    ]
    texts += [cohort.name for cohort in cohorts]
    texts += [organisation.name for organisation in organisations]
    texts += [
        text for item in (*courses, *topics, *forms) for text in (item.title, item.slug)
    ]
    texts += [question.question for question in form_questions]
    return [text for text in texts if TEST_DATA_PATTERN.search(text)]
