"""Tests for allauth's account-management pages: the email and password pages
redirect to Personal details, and the remaining ones render in the account
shell shaped like the panel pages."""

from __future__ import annotations

from datetime import timedelta
from importlib import import_module
from typing import cast

import lxml.html
import pytest
import time_machine
from allauth.account.forms import default_token_generator
from allauth.account.models import EmailAddress, EmailConfirmationHMAC
from allauth.account.utils import user_pk_to_url_str
from pytest_django.fixtures import SettingsWrapper

from django.contrib.sites.models import Site
from django.core.cache import cache
from django.template import Engine, RequestContext, Template
from django.template.base import Origin
from django.test import Client, RequestFactory
from django.test.utils import override_settings
from django.urls import include, path, reverse
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.accounts.tests.password_validators import EMAIL_SIMILARITY_VALIDATORS
from freedom_ls.tests.shell_page import assert_renders_one_shell

SHELL_HOSTS = [
    "interface-main",
    "app-modal",
    "app-modal-body",
    "quick-view",
    "scope-announcer",
]

# A management page as allauth writes one: a heading element, then a form
# element with a body and a submit button among its actions.
STUB_MANAGE_PAGE = """{% extends "allauth/layouts/manage.html" %}{% load allauth %}
{% block head_title %}Sessions{% endblock head_title %}
{% block content %}
    {% element h1 %}Sessions{% endelement %}
    {% element form method="post" action="/stub/" %}
        {% slot body %}<p>Your signed-in sessions.</p>{% endslot %}
        {% slot actions %}{% element button type="submit" %}Sign out the others{% endelement %}{% endslot %}
    {% endelement %}
{% endblock content %}
"""


@pytest.fixture
def signed_in(db: None, mock_site_context: Site) -> tuple[Client, User]:
    user = cast(User, UserFactory())
    EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=True
    )
    client = Client()
    client.force_login(user)
    return client, user


def _fragment_and_page(client: Client, url: str) -> tuple[str, str, str]:
    """Follow the redirect at `url`: the path and fragment it names, and the
    page at that path."""
    response = client.get(url)
    assert response.status_code == 302
    path, _, fragment = response["Location"].partition("#")
    return path, fragment, client.get(path).content.decode()


@pytest.mark.parametrize(
    ("url_name", "panel_heading"),
    [("account_email", "Email addresses"), ("account_change_password", "Password")],
)
def test_the_email_and_password_pages_redirect_to_their_own_panel(
    signed_in: tuple[Client, User], url_name: str, panel_heading: str
) -> None:
    """The redirect used to land at the top of Personal details, so the
    Password panel was several screens down on a phone. It now carries the
    fragment of the panel that replaced the page, and that id is on the page."""
    client, _ = signed_in

    target, fragment, page = _fragment_and_page(client, reverse(url_name))

    assert target == reverse(
        "accounts:account_profile", kwargs={"path_string": "personal-details"}
    )
    (panel,) = lxml.html.fromstring(page).xpath("//*[@id=$id]", id=fragment)
    assert panel_heading in panel.text_content()


@pytest.mark.parametrize("page_path", ["email/", "password/change/"])
def test_the_redirect_names_a_panel_wherever_the_account_urls_are_mounted(
    signed_in: tuple[Client, User], settings: SettingsWrapper, page_path: str
) -> None:
    """The panel's id comes from its URL, so a project that mounts these URLs
    somewhere other than /accounts/ has different ids."""
    # The project's own URLs, with the account URLs mounted a second time
    # under another prefix. Listed first, so a reverse answers with that mount.
    settings.ROOT_URLCONF = (
        path("my/account/", include("freedom_ls.accounts.urls")),
        *import_module(settings.ROOT_URLCONF).urlpatterns,
    )
    client, _ = signed_in

    target, fragment, page = _fragment_and_page(client, f"/my/account/{page_path}")

    assert target == "/my/account/profile/personal-details"
    assert len(lxml.html.fromstring(page).xpath("//*[@id=$id]", id=fragment)) == 1


def test_the_set_password_page_answers_in_the_entrance_layout(
    signed_in: tuple[Client, User],
) -> None:
    """A claimed application sends its new user here with a `next`. It is a
    step on the way in, laid out like the login page, not an account panel."""
    client, user = signed_in
    user.set_unusable_password()
    user.save()
    client.force_login(user)

    response = client.get(reverse("account_set_password"), {"next": "/somewhere/"})

    html = response.content.decode()
    assert response.status_code == 200
    assert 'id="sidebar-nav"' not in html
    assert "data-page-header" not in html
    assert 'name="password1"' in html
    assert 'value="/somewhere/"' in html


def test_reauthenticate_page_has_no_account_sidebar(
    signed_in: tuple[Client, User],
) -> None:
    client, _ = signed_in

    response = client.get(reverse("account_reauthenticate"))

    assert response.status_code == 200
    assert 'id="sidebar-nav"' not in response.content.decode()


@pytest.fixture
def stub_manage_page(signed_in: tuple[Client, User]) -> lxml.html.HtmlElement:
    _, user = signed_in
    request = RequestFactory().get("/stub/")
    request.user = user
    # allauth reads the layout from the template names in the extends chain,
    # so the stub needs a name of its own.
    template = Template(
        STUB_MANAGE_PAGE,
        origin=Origin(name="stub_manage_page.html", template_name="stub.html"),
        engine=Engine.get_default(),
    )
    html = template.render(RequestContext(request))
    return lxml.html.fromstring(html)


def test_a_management_page_renders_in_the_account_shell(
    stub_manage_page: lxml.html.HtmlElement,
) -> None:
    assert stub_manage_page.cssselect('nav#sidebar-nav[aria-label="Account"]')
    for host in SHELL_HOSTS:
        assert stub_manage_page.get_element_by_id(host) is not None
    assert stub_manage_page.cssselect('[data-storage-key="sidebar-account"]')
    assert_renders_one_shell(lxml.html.tostring(stub_manage_page).decode())


def test_a_management_page_puts_the_toggle_in_the_heading_row(
    stub_manage_page: lxml.html.HtmlElement,
) -> None:
    (toggle,) = stub_manage_page.cssselect('button[aria-label="Open navigation panel"]')
    (heading,) = stub_manage_page.cssselect("#interface-main h1")

    assert toggle.getparent() is heading.getparent()
    assert heading.text_content().strip() == "Sessions"
    band = toggle.getparent().getparent()
    assert band.get("data-page-header") is not None
    assert "panel-surface" in band.get("class").split()


def test_a_management_page_sits_on_the_panel_canvas(
    stub_manage_page: lxml.html.HtmlElement,
) -> None:
    main = stub_manage_page.get_element_by_id("interface-main")

    assert "panel-canvas" in main.get("class").split()


def test_a_management_page_form_is_a_card_with_its_buttons_in_the_footer(
    stub_manage_page: lxml.html.HtmlElement,
) -> None:
    (form,) = stub_manage_page.cssselect('form[action="/stub/"]')
    (card,) = form.cssselect(".panel-surface")
    (submit,) = form.cssselect('button[type="submit"]')

    assert "Your signed-in sessions." in card.text_content()
    assert submit.getparent().tag == "footer" or any(
        ancestor.tag == "footer" for ancestor in submit.iterancestors()
    )
    assert "btn-sm" in submit.get("class").split()


def test_the_sign_out_page_puts_its_card_inside_a_full_width_canvas_region(
    signed_in: tuple[Client, User],
) -> None:
    """The sign out card used to be a direct child of the content column, so
    the header band and the content began at different x positions. It now
    sits inside a canvas wrapper that carries the gutter, as the personal
    details page does, and the question and the button share one card."""
    client, _user = signed_in

    response = client.get(reverse("account_logout"))

    assert response.status_code == 200
    page = lxml.html.fromstring(response.content.decode())
    main = page.get_element_by_id("interface-main")
    children = [child for child in main if child.tag == "div"]
    band, *rest = children
    assert band.get("data-page-header") is not None
    (form,) = main.cssselect("form[action$='/logout/']")
    assert form.getparent() is not main
    (canvas,) = [child for child in rest if form in child.iterdescendants()]
    assert "panel-canvas" in canvas.get("class").split()
    (card,) = form.cssselect(".panel-surface")
    assert "Are you sure you want to sign out?" in card.text_content()
    assert card.cssselect('button[type="submit"]')


@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
def test_password_reset_names_the_email_address_when_the_password_is_too_similar(
    db: None, mock_site_context: Site
) -> None:
    user = UserFactory(email="kim.ndlovu@example.com")
    url = reverse(
        "account_reset_password_from_key",
        kwargs={
            "uidb36": user_pk_to_url_str(user),
            "key": default_token_generator.make_token(user),
        },
    )
    client = Client()
    key_form = client.get(url, follow=True)

    response = client.post(
        key_form.redirect_chain[-1][0] if key_form.redirect_chain else url,
        {
            "password1": "kim.ndlovu@exa",  # pragma: allowlist secret
            "password2": "kim.ndlovu@exa",  # pragma: allowlist secret
        },
    )

    content = response.content.decode()
    assert "The password is too similar to the email address." in content
    assert "username" not in content


def _password_page(url: str, client: Client) -> lxml.html.HtmlElement:
    return lxml.html.fromstring(client.get(url, follow=True).content.decode())


@pytest.fixture
def signup_page(db: None, mock_site_context: Site) -> lxml.html.HtmlElement:
    return _password_page(reverse("account_signup"), Client())


@pytest.fixture
def set_password_page(signed_in: tuple[Client, User]) -> lxml.html.HtmlElement:
    client, user = signed_in
    user.set_unusable_password()
    user.save()
    client.force_login(user)
    return _password_page(reverse("account_set_password"), client)


@pytest.fixture
def reset_from_key_page(db: None, mock_site_context: Site) -> lxml.html.HtmlElement:
    user = UserFactory()
    url = reverse(
        "account_reset_password_from_key",
        kwargs={
            "uidb36": user_pk_to_url_str(user),
            "key": default_token_generator.make_token(user),
        },
    )
    return _password_page(url, Client())


@pytest.fixture
def reauthenticate_page(signed_in: tuple[Client, User]) -> lxml.html.HtmlElement:
    client, _ = signed_in
    return _password_page(reverse("account_reauthenticate"), client)


# allauth 65.18 started setting autocomplete="new-password" on the confirmation
# field of its set-password and reset-password forms; earlier versions leave it
# unset. A host project resolves its own allauth version, so both are accepted.
_CONFIRMATION_AUTOCOMPLETES = (None, "new-password")


@pytest.mark.parametrize(
    ("page_fixture", "autocompletes"),
    [
        ("signup_page", [("new-password",), ("new-password",)]),
        ("set_password_page", [("new-password",), _CONFIRMATION_AUTOCOMPLETES]),
        ("reset_from_key_page", [("new-password",), _CONFIRMATION_AUTOCOMPLETES]),
        ("reauthenticate_page", [("current-password",)]),
    ],
)
def test_each_password_input_has_one_masked_show_hide_button(
    request: pytest.FixtureRequest,
    page_fixture: str,
    autocompletes: list[tuple[str | None, ...]],
) -> None:
    page = request.getfixturevalue(page_fixture)

    inputs = page.cssselect("input[type=password]")
    buttons = page.cssselect('[x-data="showHidePassword"] button')

    assert [button.get("aria-controls") for button in buttons] == [
        field.get("id") for field in inputs
    ]
    assert len(inputs) == len(autocompletes)
    for field, allowed in zip(inputs, autocompletes, strict=True):
        assert field.get("autocomplete") in allowed
    assert [button.get("type") for button in buttons] == ["button"] * len(inputs)
    assert [button.get("x-cloak") is not None for button in buttons] == [True] * len(
        inputs
    )
    assert len(page.cssselect('svg[data-icon="show_password"]')) == len(inputs)
    assert len(page.cssselect('span[aria-live="polite"]')) == len(inputs)


@pytest.mark.django_db
def test_a_failed_signup_rerenders_each_password_input_with_its_button_and_error(
    mock_site_context: Site,
) -> None:
    response = Client().post(
        reverse("account_signup"),
        {
            "email": "kim.ndlovu@example.com",
            "password1": "Tr0ub4dor&3-horse",  # pragma: allowlist secret
            "password2": "a-different-password",  # pragma: allowlist secret
            "first_name": "Kim",
            "last_name": "Ndlovu",
            "accept_terms": "on",
            "accept_privacy": "on",
        },
    )

    page = lxml.html.fromstring(response.content.decode())
    (password2,) = page.cssselect("input[name=password2]")
    (error,) = page.cssselect("#" + password2.get("aria-describedby"))
    assert len(page.cssselect('[x-data="showHidePassword"] button')) == 2
    assert error.text_content().strip()


@pytest.mark.parametrize(
    ("verified", "key_suffix", "expected_text"),
    [
        (False, "", "This link has expired"),
        (True, "", "already verified"),
        (False, "x", "This link doesn't work"),
    ],
)
def test_the_confirm_page_renders_each_state_in_the_entrance_layout(
    db: None,
    mock_site_context: Site,
    verified: bool,
    key_suffix: str,
    expected_text: str,
) -> None:
    user = cast(User, UserFactory())
    address = EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=verified
    )
    with time_machine.travel(timezone.now() - timedelta(days=10)):
        key = EmailConfirmationHMAC(address).key

    response = Client().get(reverse("account_confirm_email", args=[key + key_suffix]))

    html = response.content.decode()
    assert response.status_code == 200
    assert expected_text in html
    assert 'id="sidebar-nav"' not in html


@override_settings(ACCOUNT_RATE_LIMITS={"confirm_email": "1/3m/key"})
def test_the_rate_limited_resend_re_renders_in_the_entrance_layout(
    db: None, mock_site_context: Site
) -> None:
    cache.clear()
    user = cast(User, UserFactory())
    address = EmailAddress.objects.create(
        user=user, email=user.email, primary=True, verified=False
    )
    with time_machine.travel(timezone.now() - timedelta(days=10)):
        key = EmailConfirmationHMAC(address).key
    client = Client()
    url = reverse("accounts:resend_email_verification_link")
    client.post(url, {"key": key})

    response = client.post(url, {"key": key})

    html = response.content.decode()
    assert response.status_code == 429
    assert 'id="sidebar-nav"' not in html
    assert "Wait a little" in html


def _assert_rules_once_before_the_password_input(page: lxml.html.HtmlElement) -> None:
    (rules,) = page.cssselect("ul#password-rules")
    rule_items = [item.text_content() for item in rules.cssselect("li")]
    assert len(rule_items) == 1
    assert page.text_content().count(rule_items[0]) == 1
    inputs = page.cssselect("input[name=password1]")
    (password1,) = inputs
    assert password1.get("aria-describedby") == "password-rules"
    document_order = list(page.iter())
    assert document_order.index(rules) < document_order.index(password1)


@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
@pytest.mark.parametrize(
    "page_fixture", ["signup_page", "set_password_page", "reset_from_key_page"]
)
def test_each_new_password_page_shows_the_rules_once_before_the_input(
    page_fixture: str, request: pytest.FixtureRequest
) -> None:
    page = request.getfixturevalue(page_fixture)
    _assert_rules_once_before_the_password_input(page)


@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
def test_the_password_panel_shows_the_rules_once_before_the_input(
    signed_in: tuple[Client, User],
) -> None:
    client, _ = signed_in
    response = client.get(
        reverse("accounts:account_profile", kwargs={"path_string": "personal-details"})
    )
    page = lxml.html.fromstring(response.content.decode())
    _assert_rules_once_before_the_password_input(page)


@override_settings(AUTH_PASSWORD_VALIDATORS=[])
@pytest.mark.parametrize(
    "page_fixture", ["signup_page", "set_password_page", "reset_from_key_page"]
)
def test_no_rules_render_without_validators(
    page_fixture: str, request: pytest.FixtureRequest
) -> None:
    page = request.getfixturevalue(page_fixture)
    assert not page.cssselect("#password-rules")
    (password1,) = page.cssselect("input[name=password1]")
    assert password1.get("aria-describedby") is None


@override_settings(AUTH_PASSWORD_VALIDATORS=EMAIL_SIMILARITY_VALIDATORS)
def test_the_login_page_keeps_its_forgot_password_link(
    db: None, mock_site_context: Site
) -> None:
    page = _password_page(reverse("account_login"), Client())
    assert "Forgot your password?" in page.text_content()
    assert not page.cssselect("#password-rules")


def test_password_reset_cancel_is_quieter_than_the_change_password_button(
    reset_from_key_page: lxml.html.HtmlElement,
) -> None:
    """Cancel used to render as a second filled primary button."""
    buttons = {
        button.text_content().strip(): button
        for button in reset_from_key_page.cssselect("button[data-variant]")
    }

    assert buttons["Change Password"].get("data-variant") == "primary"
    assert buttons["Cancel"].get("data-variant") == "secondary"
    assert buttons["Cancel"].get("type") == "submit"
    assert buttons["Cancel"].get("form") == "logout-from-stage"
