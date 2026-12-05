"""A lookup of one learner's registration for one course names which run it wants.

A restarted course leaves a superseded registration beside the current one for
the same learner and course, so `.get()` or `.first()` on those two keys alone
can return the earlier run or raise on two matches.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import NamedTuple

import pytest

MODEL = "LearnerCourseRegistration"
TERMINALS = {"get", "get_or_create", "update_or_create", "first"}
LEARNER_KEYS = {"learner", "learner_id", "learner__user"}
COURSE_KEYS = {"course", "course_id"}
RUN_FILTERS = {"NOT_SUPERSEDED", "LEARNER_REGISTRATION_GRANTS_ACCESS"}
RUN_FILTER_PREFIX = "superseded_at"

PACKAGE_ROOT = Path(__file__).parents[3]
EXCLUDED_DIRECTORIES = {"tests", "migrations"}


class Lookup(NamedTuple):
    """A call chain from the model to one learner-and-course lookup."""

    where: str
    names: frozenset[str]

    @property
    def names_a_run(self) -> bool:
        return bool(self.names & RUN_FILTERS) or any(
            name.startswith(RUN_FILTER_PREFIX) for name in self.names
        )


def _chain_names(call: ast.Call) -> frozenset[str] | None:
    """Every keyword name and bare name passed by the calls of the chain ending
    in `call`, or None when the chain does not start at the model."""
    names: set[str] = set()
    node: ast.expr = call
    while True:
        if isinstance(node, ast.Call):
            for argument in node.args:
                names.update(
                    n.id for n in ast.walk(argument) if isinstance(n, ast.Name)
                )
            names.update(keyword.arg for keyword in node.keywords if keyword.arg)
            node = node.func
        elif isinstance(node, ast.Attribute):
            node = node.value
        else:
            is_model = isinstance(node, ast.Name) and node.id == MODEL
            return frozenset(names) if is_model else None


def learner_course_lookups(path: Path) -> list[Lookup]:
    """Each chain in `path` that starts at the model, ends in a TERMINALS call
    and names both a learner key and a course key."""
    tree = ast.parse(path.read_text())
    found: list[Lookup] = []
    for node in ast.walk(tree):
        if not (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in TERMINALS
        ):
            continue
        names = _chain_names(node)
        if names and names & LEARNER_KEYS and names & COURSE_KEYS:
            found.append(
                Lookup(
                    f"{path.relative_to(PACKAGE_ROOT.parent) if path.is_relative_to(PACKAGE_ROOT) else path}:{node.lineno}",
                    names,
                )
            )
    return found


def production_lookups() -> list[Lookup]:
    """The learner-and-course lookups in every .py file under freedom_ls/,
    minus tests/ and migrations/ directories."""
    return [
        lookup
        for path in sorted(PACKAGE_ROOT.rglob("*.py"))
        if not EXCLUDED_DIRECTORIES & set(path.relative_to(PACKAGE_ROOT).parts)
        for lookup in learner_course_lookups(path)
    ]


@pytest.mark.parametrize(
    "lookup", production_lookups(), ids=lambda lookup: lookup.where
)
def test_a_production_lookup_names_a_run_filter(lookup: Lookup) -> None:
    assert lookup.names_a_run


@pytest.mark.parametrize(
    "source",
    [
        "LearnerCourseRegistration.objects.get(learner=a, course=b)",
        "LearnerCourseRegistration._base_manager.get(learner__user=a, course=b)",
        "LearnerCourseRegistration.objects.get_or_create(learner=a, course_id=b)",
        "LearnerCourseRegistration.objects.update_or_create(learner_id=a, course=b)",
        "LearnerCourseRegistration._base_manager.filter(learner=a, course=b).first()",
        "LearnerCourseRegistration.objects.filter(learner=a).filter(course=b).first()",
    ],
)
def test_a_lookup_with_no_run_filter_is_found_and_fails(
    tmp_path: Path, source: str
) -> None:
    module = tmp_path / "lookups.py"
    module.write_text(f"{source}\n")

    lookups = learner_course_lookups(module)

    assert [lookup.names_a_run for lookup in lookups] == [False]


@pytest.mark.parametrize(
    "source",
    [
        "LearnerCourseRegistration.objects.get(learner=a, course=b, superseded_at=None)",
        "LearnerCourseRegistration.objects.get_or_create(learner=a, course=b, superseded_at__isnull=True)",
        "LearnerCourseRegistration._base_manager.filter(NOT_SUPERSEDED, learner=a, course=b).first()",
        "LearnerCourseRegistration.objects.filter(LEARNER_REGISTRATION_GRANTS_ACCESS, learner=a, course=b).first()",
    ],
)
def test_a_lookup_that_names_a_run_filter_passes(tmp_path: Path, source: str) -> None:
    module = tmp_path / "lookups.py"
    module.write_text(f"{source}\n")

    lookups = learner_course_lookups(module)

    assert [lookup.names_a_run for lookup in lookups] == [True]


@pytest.mark.parametrize(
    "source",
    [
        "LearnerCourseRegistration.objects.filter(course=b).first()",
        "LearnerCourseRegistration.objects.filter(learner=a, course=b).count()",
        "Other.objects.get(learner=a, course=b)",
    ],
)
def test_a_call_that_is_not_a_learner_and_course_lookup_is_not_collected(
    tmp_path: Path, source: str
) -> None:
    module = tmp_path / "lookups.py"
    module.write_text(f"{source}\n")

    assert learner_course_lookups(module) == []
