"""The end of a public page's address: its format, and who may take it."""

import re
from itertools import count

from django.core.exceptions import ValidationError
from django.utils.text import slugify

from freedom_ls.base.site_names import own_names
from freedom_ls.public_profiles.models import ProfileHandle, PublicProfile

MIN_LENGTH = 3
MAX_LENGTH = 30
HANDLE_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
#: Names that would pose as the site.
RESERVED_HANDLES = frozenset(
    {"admin", "support", "help", "official", "staff", "security"}
)


def validate_handle_format(handle: str) -> None:
    if not (
        MIN_LENGTH <= len(handle) <= MAX_LENGTH and HANDLE_PATTERN.fullmatch(handle)
    ):
        raise ValidationError(
            "Use 3 to 30 letters, numbers and single hyphens, "
            "with no hyphen at either end.",
            code="handle_format",
        )


def is_available(profile: PublicProfile, handle: str) -> bool:
    """Whether this profile may take the handle. One it holds itself is free to
    it; anyone else's, current or held, is not."""
    if handle in RESERVED_HANDLES or handle in own_names(profile.site.name):
        return False
    # Scoped by the profile's own site, which is where handles must be unique.
    others = ProfileHandle._base_manager.filter(site=profile.site, handle=handle)
    return not others.exclude(profile=profile).exists()


def suggest_handle(profile: PublicProfile) -> str:
    """The current handle, or a free one made from the owner's name, or an empty
    string when the name gives nothing usable."""
    current = profile.handles.filter(is_current=True).first()
    if current is not None:
        return current.handle
    name = re.sub(r"[-_]+", "-", slugify(profile.public_name)).strip("-")
    base = name[:MAX_LENGTH].rstrip("-")
    if len(base) < MIN_LENGTH:
        return ""
    if is_available(profile, base):
        return base
    for number in count(2):
        suffix = f"-{number}"
        candidate = base[: MAX_LENGTH - len(suffix)].rstrip("-") + suffix
        if is_available(profile, candidate):
            break
    return candidate
