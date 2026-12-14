"""Filling an organisation's logo fields from fixture files."""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

from django.core.files import File

from freedom_ls.organisations.models import Organisation


def logo_fixtures(directory: Path, prefix: str) -> tuple[tuple[str, Path], ...]:
    """Each organisation logo field, with the fixture <prefix>-<kind>.png in
    `directory` that fills it."""
    return (
        ("logo", directory / f"{prefix}-logo.png"),
        ("logo_on_dark", directory / f"{prefix}-logo-on-dark.png"),
        ("profile_logo", directory / f"{prefix}-profile-logo.png"),
    )


def fill_empty_logos(
    organisation: Organisation, logos: Sequence[tuple[str, Path]]
) -> None:
    """Set each logo field from its fixture, only when the field is empty, so a logo
    someone replaced by hand survives a re-run."""
    for field_name, path in logos:
        field = getattr(organisation, field_name)
        if not field:
            with path.open("rb") as handle:
                field.save(path.name, File(handle), save=True)
