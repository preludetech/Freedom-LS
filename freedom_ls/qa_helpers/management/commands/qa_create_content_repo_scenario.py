"""Create the content repo the manual's save-a-content-repo flow saves.

One repo on the site, ``Warehouse courses``, with a stored token and no saves. Its clone
URL is on a reserved domain, so a save of it fails unless the run answers for that host:
``.claude/user-docs/flows.md`` says how, under the flow.

Idempotent: a second run finds the repo by name and writes its fields again. Its saves and
the content they wrote are left alone.

Usage:
    uv run python manage.py qa_create_content_repo_scenario
    uv run python manage.py qa_create_content_repo_scenario --site-name DemoDev
"""

from typing import cast

import djclick as click

from freedom_ls.content_engine.factories import ContentRepoFactory
from freedom_ls.content_engine.models import ContentRepo
from freedom_ls.qa_helpers.management.commands.qa_create_report_course import (
    _get_site,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

REPO_NAME = "Warehouse courses"
CLONE_URL = "https://git.yourbrand.test/training/warehouse-courses.git"
CONTENT_PATH = "courses"
TOKEN = "warehouse-courses-read-only"  # noqa: S105  # pragma: allowlist secret  # opens nothing


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Create or reset the content repo and print its admin path."""
    site = _get_site(site_name)
    ensure_your_brand_organisation(site)
    repo = ContentRepo._base_manager.filter(site=site, name=REPO_NAME).first()
    if repo is None:
        repo = cast(ContentRepo, ContentRepoFactory(site=site, name=REPO_NAME))
    repo.clone_url = CLONE_URL
    repo.default_branch = "main"
    repo.content_path = CONTENT_PATH
    repo.token = TOKEN
    repo.save()
    click.secho(f"Content repo: {repo.name}", fg="green")
    click.echo(f"  /admin/freedom_ls_content_engine/contentrepo/{repo.pk}/change/")
