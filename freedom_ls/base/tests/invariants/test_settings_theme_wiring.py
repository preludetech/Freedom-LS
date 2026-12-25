"""An unknown theme slug stops the settings from loading with a named error."""

from __future__ import annotations

import pytest

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from freedom_ls.base.theming import resolve_theme_dir


def test_unknown_theme_slug_raises_improperly_configured() -> None:
    with pytest.raises(ImproperlyConfigured) as exc:
        resolve_theme_dir("does-not-exist", list(settings.FLS_THEMES_DIRS))

    msg = str(exc.value)
    assert "does-not-exist" in msg
