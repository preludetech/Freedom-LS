"""How another app adds a section to the account area."""

from __future__ import annotations

from collections.abc import Callable

from panel_framework.views import SectionConfig

from django.core.exceptions import ImproperlyConfigured
from django.http import HttpRequest

from .sidebar import SIDEBAR_ENTRIES, SidebarEntry
from .views import ACCOUNT_AREA_NAV

__all__ = ["contribute_section"]


def contribute_section(
    section: SectionConfig, *, label: Callable[[HttpRequest], str]
) -> None:
    """Add another app's section to the account area and its sidebar, after the
    sections already there. The section's url_name is its URL segment, so it must
    never change once shipped. Call it from AppConfig.ready()."""
    existing = [entry for group in ACCOUNT_AREA_NAV for entry in group.sections]
    # Django runs ready() again when the installed apps are overridden.
    if section in existing:
        return
    if any(other.url_name == section.url_name for other in existing):
        raise ImproperlyConfigured(
            f"The account area already has a section called {section.url_name!r}."
        )
    ACCOUNT_AREA_NAV[0].sections.append(section)
    # After the last section's entry, so the pages that are not sections stay last.
    position = max(
        index
        for index, entry in enumerate(SIDEBAR_ENTRIES)
        if entry.section is not None
    )
    SIDEBAR_ENTRIES.insert(
        position + 1,
        SidebarEntry(label, "accounts:account_profile", section=section),
    )
