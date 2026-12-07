"""Guards the modules that show a sitting's result against reading the system mark.

A sitting's `scores` is what the system marked; `effective_scores()` is what a mark
moderator's changes leave, and every place a result is shown reads that one. A reader
that takes `.scores` raw shows the system mark as if no mark moderation had happened,
and would do so quietly, so each named reader is scanned for a raw `.scores` read and
may hold only the reads listed here, each with the reason it is right.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]
APP_ROOT = REPO_ROOT / "freedom_ls"

LEARNER_TEMPLATES = APP_ROOT / "learner_interface/templates/learner_interface"
EDUCATOR_TEMPLATES = APP_ROOT / "educator_interface/templates/educator_interface"
REPORT_PARTIALS = APP_ROOT / "reports/templates/reports/partials"

# An attribute read (`fp.scores`, `form_progress.scores.items`) or a subscript
# (`attempt["scores"]`). A dictionary key being built, as in a template context, is
# not a read.
RAW_SCORES_READ = re.compile(r"\.scores\b|\[[\"']scores[\"']\]")

READERS: list[Path] = [
    APP_ROOT / "learner_interface/views.py",
    LEARNER_TEMPLATES / "course_form_complete.html",
    LEARNER_TEMPLATES / "partials/exam_score_ring.html",
    LEARNER_TEMPLATES / "partials/exam_previous_attempts.html",
    EDUCATOR_TEMPLATES / "partials/quiz_attempt_verdict.html",
    EDUCATOR_TEMPLATES / "partials/learner_course_quiz_latest.html",
    EDUCATOR_TEMPLATES / "quick_views/quiz_attempt.html",
    EDUCATOR_TEMPLATES / "panels/cohort_report_body_region.html",
    APP_ROOT / "reports/gather.py",
    *sorted(REPORT_PARTIALS.glob("*.html")),
    APP_ROOT / "learner_progress/admin.py",
]

# The raw reads each reader may hold, as the stripped source line, with why. A reader
# absent from this map allows none.
ALLOWED_RAW_READS: dict[Path, dict[str, str]] = {
    APP_ROOT / "reports/gather.py": {
        "system=score_summary(fp.scores, form),": (
            "The system side of `score_attempt`: the report shows the system "
            "result beside the effective one for a moderated sitting."
        ),
    },
}


def _raw_reads(path: Path) -> list[str]:
    return [
        line.strip()
        for line in path.read_text().splitlines()
        if RAW_SCORES_READ.search(line)
    ]


@pytest.mark.parametrize(
    "reader", READERS, ids=[str(path.relative_to(APP_ROOT)) for path in READERS]
)
def test_a_reader_takes_the_effective_scores_not_the_raw_ones(reader: Path) -> None:
    assert _raw_reads(reader) == list(ALLOWED_RAW_READS.get(reader, {}))


def test_every_allowed_raw_read_names_a_listed_reader() -> None:
    assert set(ALLOWED_RAW_READS) <= set(READERS)
