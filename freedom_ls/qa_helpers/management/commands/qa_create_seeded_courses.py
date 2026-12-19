"""Build the seeded courses flows start on, in the Your Brand organisation.

Every course comes from ``freedom_ls/qa_helpers/seeded_courses.py`` and is built
straight into the database, so a project that cannot run ``content_save`` can still
walk it. Idempotent: a second run finds each course, part, topic and quiz by slug and
makes no copies.

Usage:
    uv run python manage.py qa_create_seeded_courses
    uv run python manage.py qa_create_seeded_courses --site-name DemoDev
"""

import djclick as click

from freedom_ls.qa_helpers import seeded_courses
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _get_site,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Create or reset every seeded course and print its title and slug."""
    site = _get_site(site_name)
    click.secho("\n--- Seeded courses ---", fg="cyan", bold=True)
    for name in sorted(vars(seeded_courses)):
        if not (name.startswith("ensure_") and name.endswith("_course")):
            continue
        course = getattr(seeded_courses, name)(site)
        click.secho(f"Course: {course.title}  [slug: {course.slug}]", fg="green")
