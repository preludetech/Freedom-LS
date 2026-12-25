"""Which addresses a social link field accepts."""

import pytest

from django.core.exceptions import ValidationError

from freedom_ls.public_profiles.social_links import SOCIAL_LINKS, SocialUrlField

LINKS = {link.field_name: link for link in SOCIAL_LINKS}


def _clean(field_name: str, value: str) -> str:
    return SocialUrlField(LINKS[field_name]).clean(value)


@pytest.mark.parametrize(
    ("field_name", "typed", "stored"),
    [
        ("linkedin_url", "linkedin.com/in/ada", "https://linkedin.com/in/ada"),
        ("linkedin_url", "https://za.linkedin.com/in/ada", None),
        ("github_url", "http://GitHub.com/ada", None),
        ("x_url", "https://twitter.com/ada", None),
        ("x_url", "x.com/ada", "https://x.com/ada"),
        ("website_url", "ada.example.org/cv", "https://ada.example.org/cv"),
        ("website_url", "", ""),
    ],
)
def test_an_address_on_the_network_is_accepted(field_name, typed, stored):
    assert _clean(field_name, typed) == (typed if stored is None else stored)


@pytest.mark.parametrize(
    ("field_name", "typed"),
    [
        ("linkedin_url", "https://linkedin.com.evil.example/in/ada"),
        ("linkedin_url", "https://notlinkedin.com/in/ada"),
        ("linkedin_url", "javascript:alert(1)"),
        ("website_url", "javascript:alert(1)"),
        ("website_url", "ftp://example.com/cv"),
        ("linkedin_url", "https://evil.example@linkedin.com/in/ada"),
        ("linkedin_url", "https://evil.example\\@linkedin.com/in/ada"),
        ("website_url", "https://example.com\\cv"),
        ("website_url", "not an address"),
        ("website_url", "https://[not-an-ip"),
        ("website_url", "https://example.com/" + "a" * 500),
    ],
)
def test_any_other_address_gets_the_one_error_of_the_field(field_name, typed):
    with pytest.raises(ValidationError) as refused:
        _clean(field_name, typed)

    assert [error.code for error in refused.value.error_list] == ["social_link"]
