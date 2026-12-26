"""The account area's sidebar: the pages an account holder moves between.

The entries cover pages of this app and of allauth, so the list is data here
rather than a panel-framework navigation group.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from panel_framework.views import SectionConfig

from django.http import HttpRequest
from django.urls import NoReverseMatch, reverse

from .panels.personal_details.config import PersonalDetailsConfig


@dataclass(frozen=True)
class SidebarEntry:
    label: str | Callable[[HttpRequest], str]
    url_name: str
    #: Other URL names this entry is the current page for.
    also_current_for: tuple[str, ...] = ()
    #: Shown only when its URL resolves, for allauth apps a project may not enable.
    optional: bool = False
    #: The panel section the entry opens, for an entry on the account area's own view.
    section: SectionConfig | None = None


@dataclass(frozen=True)
class CurrentSidebarEntry:
    label: str
    url: str
    is_current: bool


SIDEBAR_ENTRIES: list[SidebarEntry] = [
    SidebarEntry(
        "Personal details", "accounts:account_profile", section=PersonalDetailsConfig
    ),
    SidebarEntry("Account connections", "socialaccount_connections", optional=True),
    SidebarEntry("Two-factor authentication", "mfa_index", optional=True),
    SidebarEntry("Sessions", "usersessions_list", optional=True),
]


def sidebar_entries(request: HttpRequest) -> list[CurrentSidebarEntry]:
    """Each entry's label, URL and whether it is the page `request` is on, read
    from request.resolver_match. An entry for a section is left out when the
    section is not in the menu for `request`, and an optional entry when its URL
    does not reverse (NoReverseMatch)."""
    match = request.resolver_match
    current_view = match.view_name if match is not None else ""
    path_string = match.kwargs.get("path_string", "") if match is not None else ""
    current_section = path_string.split("/", 1)[0]
    entries: list[CurrentSidebarEntry] = []
    for entry in SIDEBAR_ENTRIES:
        section = entry.section
        if section is not None and not section.is_in_menu(request):
            continue
        kwargs = {"path_string": section.url_name} if section is not None else None
        try:
            url = reverse(entry.url_name, kwargs=kwargs)
        except NoReverseMatch:
            if entry.optional:
                continue
            raise
        is_current = current_view in (entry.url_name, *entry.also_current_for)
        # One view serves every section, so the view name alone would mark them
        # all as current.
        if section is not None:
            is_current = is_current and current_section == section.url_name
        label = entry.label if isinstance(entry.label, str) else entry.label(request)
        entries.append(CurrentSidebarEntry(label=label, url=url, is_current=is_current))
    return entries
