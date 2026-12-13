"""Rename the users a user-manual persona map names, so screenshots show realistic people.

The persona map has one line per persona, ``- <email> | <new email> | <new password> |
<new display name>``. A trailing comment (two or more spaces, then ``#`` to the end of the line)
is dropped before the line is split. Every other line is a note.

For each line, every user whose email is the first field, on any site, gets the new email,
password and name, and its allauth email address becomes the new, verified primary address. A
user already at the new email on the same site is a copy an earlier run renamed, so it is
deleted first; if other rows protect it, it is deactivated and moved to a ``.invalid`` address
instead. Only emails in the map's new-email column are ever deleted, so no other account is at
risk. Safe to re-run: a line whose first email no user holds changes nothing.

Usage:
    uv run python manage.py qa_apply_persona_map .claude/user-docs/personas.md
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import djclick as click
from allauth.account.models import EmailAddress

from django.db import transaction
from django.db.models import ProtectedError, RestrictedError

from freedom_ls.accounts.models import User

_TRAILING_COMMENT = re.compile(r"\s{2,}#.*$")


@dataclass(frozen=True)
class Persona:
    email: str
    new_email: str
    password: str
    first_name: str
    last_name: str


def parse_persona_map(text: str) -> list[Persona]:
    """Read the map's persona lines by the user-docs parse rule."""
    personas: list[Persona] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        if not raw.startswith("- "):
            continue
        fields = [
            field.strip() for field in _TRAILING_COMMENT.sub("", raw[2:]).split("|")
        ]
        if len(fields) != 4 or not all(fields):
            raise click.ClickException(f"Line {number} does not hold four fields.")
        email, new_email, password, display_name = fields
        first_name, _, last_name = display_name.partition(" ")
        personas.append(Persona(email, new_email, password, first_name, last_name))
    emails = [persona.email for persona in personas]
    duplicates = sorted({email for email in emails if emails.count(email) > 1})
    if duplicates:
        raise click.ClickException(f"Emails named twice: {', '.join(duplicates)}.")
    return personas


def _retire(stale: User) -> None:
    try:
        with transaction.atomic():
            stale.delete()
    except (ProtectedError, RestrictedError):
        stale.email = f"replaced-{stale.pk}@persona-map.invalid"
        stale.is_active = False
        stale.save(update_fields=["email", "is_active"])
        EmailAddress.objects.filter(user=stale).delete()


def apply_persona(persona: Persona, renamed_emails: set[str]) -> int:
    """Rename every user holding the persona's email; return how many were renamed."""
    users = list(User._base_manager.filter(email__iexact=persona.email))
    for user in users:
        with transaction.atomic():
            if persona.new_email.lower() != persona.email.lower():
                stale_users = User._base_manager.filter(
                    site_id=user.site_id, email__iexact=persona.new_email
                ).exclude(pk=user.pk)
                for stale in stale_users:
                    if stale.email.lower() in renamed_emails:
                        _retire(stale)
            user.email = persona.new_email
            user.first_name = persona.first_name
            user.last_name = persona.last_name
            user.set_password(persona.password)
            user.save()
            EmailAddress.objects.filter(user=user).exclude(
                email__iexact=persona.new_email
            ).delete()
            EmailAddress.objects.update_or_create(
                user=user,
                email=persona.new_email,
                defaults={"verified": True, "primary": True},
            )
    return len(users)


@click.command()
@click.argument(
    "persona_map", type=click.Path(exists=True, dir_okay=False, path_type=Path)
)
def command(persona_map: Path) -> None:
    """Rename each user the PERSONA_MAP names."""
    personas = parse_persona_map(persona_map.read_text(encoding="utf-8"))
    renamed_emails = {persona.new_email.lower() for persona in personas}
    for persona in personas:
        count = apply_persona(persona, renamed_emails)
        if count:
            click.echo(f"{persona.new_email}: {count} user(s) renamed")
