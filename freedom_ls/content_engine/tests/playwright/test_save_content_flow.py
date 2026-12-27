"""A staff member saves a content repo from the admin and watches the outcome arrive."""

from pathlib import Path

import pytest
from playwright.sync_api import Page, expect
from pytest_django.fixtures import SettingsWrapper
from pytest_django.live_server_helper import LiveServer

from django.contrib.sites.models import Site
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.content_engine.models import ContentRepo, ContentRepoSave
from freedom_ls.content_engine.tasks import save_content_repo
from freedom_ls.site_aware_models.tests.site_context import drop_ambient_request
from freedom_ls.tests.playwright_fixtures import sign_in
from freedom_ls.tests.playwright_helpers import (
    QA_VIEWPORTS,
    assert_no_horizontal_overflow,
)


@pytest.mark.playwright
@pytest.mark.django_db(transaction=True)
def test_save_outcome_appears_in_the_list_without_a_reload(
    page: Page,
    live_server: LiveServer,
    live_server_site: Site,
    local_content_repo: tuple[ContentRepo, Path],
    settings: SettingsWrapper,
) -> None:
    # The POST only enqueues, so the test decides when the save runs.
    settings.TASKS = {
        "default": {"BACKEND": "django.tasks.backends.dummy.DummyBackend"}
    }
    content_repo, _source = local_content_repo
    sign_in(page, live_server, UserFactory(superuser=True))
    change_path = reverse(
        "admin:freedom_ls_content_engine_contentrepo_change", args=[content_repo.pk]
    )
    change_url = f"{live_server.url}{change_path}"
    page.goto(change_url)

    # A long path and clone URL wrap inside the card on a phone. Neither exists,
    # so the real values go back before the save is started.
    repo_row = ContentRepo._base_manager.filter(pk=content_repo.pk)
    repo_row.update(
        content_path="course_material/functionality_demo_articles",
        clone_url="https://git.example.com/org/functionality_demo_articles_and_widgets.git",
    )
    desktop = page.viewport_size
    assert desktop is not None
    page.get_by_role("link", name="Save content").click()
    page.set_viewport_size(QA_VIEWPORTS[0])
    card_body = page.get_by_role("heading", name="Save content from").locator("..")
    expect(card_body.locator("code")).to_be_visible()
    overflow = card_body.evaluate("el => el.scrollWidth - el.clientWidth")
    assert overflow <= 0, f"text runs {overflow}px past the card at phone width"
    assert_no_horizontal_overflow(page)
    repo_row.update(
        content_path=content_repo.content_path, clone_url=content_repo.clone_url
    )
    page.set_viewport_size(desktop)

    page.get_by_role("button", name="Save content").click()

    expect(page).to_have_url(change_url)
    region = page.locator("#content-repo-saves")
    row = region.locator("tbody tr")
    status = page.locator("#content-repo-save-status")
    expect(row).to_contain_text("Waiting to start")
    expect(status).to_have_text(
        f"Save of {content_repo.default_branch} is waiting to start."
    )
    # A reload would discard this marker.
    page.evaluate("window.pageNotReloaded = true")

    save = ContentRepoSave._base_manager.get(content_repo=content_repo)
    # A worker has no request.
    drop_ambient_request()
    save_content_repo(str(save.pk), save.site_id)

    expect(row).to_contain_text("Succeeded", timeout=10_000)
    # Created, updated, retired and un-retired are the last four cells.
    cells = row.get_by_role("cell")
    for position, count in enumerate(["1", "0", "0", "0"], start=5):
        expect(cells.nth(position)).to_have_text(count)
    expect(status).to_contain_text("Latest save succeeded")
    expect(status).to_contain_text("1 created, 0 updated, 0 retired, 0 un-retired.")
    expect(page.locator("#content-repo-saves[hx-trigger]")).to_have_count(0)
    expect(region).to_be_visible()
    assert page.evaluate("window.pageNotReloaded"), "the page was reloaded"
