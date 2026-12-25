"""The social links a public profile can show, and which addresses each takes."""

from dataclasses import dataclass
from urllib.parse import urlsplit

from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator


@dataclass(frozen=True)
class SocialLink:
    #: The field of `PublicProfile` that holds the address.
    field_name: str
    label: str
    #: The hosts the address may be on, subdomains included. None listed means
    #: any host.
    hosts: tuple[str, ...]
    #: What the error asks for, with its article.
    address_kind: str
    example: str

    @property
    def error_message(self) -> str:
        return f"Enter {self.address_kind} address, such as {self.example}."


SOCIAL_LINKS = (
    SocialLink(
        "linkedin_url",
        "LinkedIn",
        ("linkedin.com",),
        "a LinkedIn",
        "linkedin.com/in/your-name",
    ),
    SocialLink(
        "github_url",
        "GitHub",
        ("github.com",),
        "a GitHub",
        "github.com/your-name",
    ),
    SocialLink("x_url", "X", ("x.com", "twitter.com"), "an X", "x.com/your-name"),
    SocialLink(
        "facebook_url",
        "Facebook",
        ("facebook.com",),
        "a Facebook",
        "facebook.com/your-name",
    ),
    SocialLink(
        "instagram_url",
        "Instagram",
        ("instagram.com",),
        "an Instagram",
        "instagram.com/your-name",
    ),
    SocialLink("website_url", "Personal website", (), "a web", "example.com"),
)


class SocialUrlField(forms.URLField):
    """A web address on one link's hosts. Every refusal gives the same error."""

    # A text box: a browser's URL box would not submit an address typed without
    # a scheme.
    widget = forms.TextInput(
        attrs={"inputmode": "url", "autocapitalize": "none", "spellcheck": "false"}
    )
    default_validators = [URLValidator(schemes=["http", "https"])]

    def __init__(
        self, link: SocialLink, *, required: bool = False, max_length: int = 500
    ) -> None:
        super().__init__(
            label=link.label,
            required=required,
            max_length=max_length,
            assume_scheme="https",
        )
        self.link = link

    def clean(self, value: object) -> str:
        try:
            url = str(super().clean(value))
        except ValidationError as error:
            raise self._refusal() from error
        if url and not self._is_allowed(url):
            raise self._refusal()
        return url

    def _is_allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        # A browser and `urlsplit` can disagree about the host of an address
        # that holds a user name or a backslash.
        if "\\" in url or "@" in parts.netloc:
            return False
        host = parts.hostname or ""
        return not self.link.hosts or any(
            host == allowed or host.endswith(f".{allowed}")
            for allowed in self.link.hosts
        )

    def _refusal(self) -> ValidationError:
        return ValidationError(self.link.error_message, code="social_link")


def filled_links(addresses: object) -> list[tuple[str, str]]:
    """The label and address of each link `addresses`, a profile, has filled in."""
    return [
        (link.label, url)
        for link in SOCIAL_LINKS
        if (url := str(getattr(addresses, link.field_name)))
    ]
