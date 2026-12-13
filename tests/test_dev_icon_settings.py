"""FLS's dev settings exercise every host route of the icons app."""

import pytest

from django.conf import settings
from django.core.checks import run_checks

pytestmark = pytest.mark.fls_internal


def test_dev_settings_register_host_names_and_a_custom_set() -> None:
    assert set(settings.SEMANTIC_ICONS_NAMES) == {"dev_demo_badge", "dev_demo_marker"}
    assert set(settings.SEMANTIC_ICONS_SVG) == {"dev_demo_badge"}
    assert set(settings.SEMANTIC_ICONS_OVERRIDES) == {"dev_demo_marker"}
    assert set(settings.SEMANTIC_ICONS_SETS) == {"dev-demo"}


@pytest.mark.django_db
def test_icons_checks_report_no_errors_under_dev_settings() -> None:
    icon_messages = [m for m in run_checks() if (m.id or "").startswith("icons.")]

    assert icon_messages == []
