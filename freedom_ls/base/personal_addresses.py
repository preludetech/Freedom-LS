"""Pages whose address names a person, so nothing may store it elsewhere."""

from django.http import HttpRequest

PERSONAL_ADDRESS_URL_NAMES: set[str] = set()


def register_personal_address(url_name: str) -> None:
    """Say that the address of the view named `url_name` (with its namespace)
    names a person. A copy kept in someone else's record would outlive that
    person's erasure. Call it from AppConfig.ready()."""
    PERSONAL_ADDRESS_URL_NAMES.add(url_name)


def has_personal_address(request: HttpRequest) -> bool:
    match = request.resolver_match
    return match is not None and match.view_name in PERSONAL_ADDRESS_URL_NAMES
