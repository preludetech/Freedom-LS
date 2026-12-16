"""ForcedSiteHostMiddleware stays out of the shared and production settings."""

from __future__ import annotations

from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[4]

pytestmark = pytest.mark.fls_internal


@pytest.mark.parametrize("settings_file", ["settings_base.py", "settings_prod.py"])
def test_settings_do_not_list_the_forced_site_host_middleware(
    settings_file: str,
) -> None:
    text = (REPO_ROOT / "config" / settings_file).read_text()

    assert (
        "freedom_ls.site_aware_models.middleware.ForcedSiteHostMiddleware" not in text
    )
