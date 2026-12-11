import pytest
from lxml import html

from django.middleware import csrf
from django.test import Client, RequestFactory
from django.urls import reverse

from freedom_ls.base.views import csrf_failure, csrf_failure_category

COOKIE_PHRASE = "blocking cookies"
ORIGIN_PHRASE = "how this site is set up"
STALE_PHRASE = "open for a long time"

REASON_CASES = [
    (csrf.REASON_NO_CSRF_COOKIE, "cookie_missing", COOKIE_PHRASE),
    (csrf.REASON_BAD_ORIGIN % "https://evil.example", "origin", ORIGIN_PHRASE),
    (csrf.REASON_BAD_REFERER % "https://evil.example/", "origin", ORIGIN_PHRASE),
    (csrf.REASON_NO_REFERER, "origin", ORIGIN_PHRASE),
    (csrf.REASON_CSRF_TOKEN_MISSING, "stale_token", STALE_PHRASE),
    ("CSRF token from the POST or header incorrect.", "stale_token", STALE_PHRASE),
]


def visible_text(markup: str) -> str:
    document = html.fromstring(markup)
    for element in document.xpath("//script | //style"):
        element.drop_tree()
    return str(document.text_content())


@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_category_follows_the_reason(
    reason: str, category: str, phrase: str
) -> None:
    assert csrf_failure_category(reason) == category


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_renders_the_copy_for_its_cause(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, reason)

    assert response.status_code == 403
    assert "no-store" in response["Cache-Control"]
    assert phrase in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(("reason", "category", "phrase"), REASON_CASES)
def test_csrf_failure_visible_text_hides_django_internals(
    mock_site_context, reason: str, category: str, phrase: str
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, reason)

    text = visible_text(response.content.decode()).lower()
    assert reason.lower() not in text
    assert "csrf" not in text
    assert "token" not in text


@pytest.mark.django_db
def test_post_without_cookie_shows_the_cookie_copy(mock_site_context) -> None:
    client = Client(enforce_csrf_checks=True)

    response = client.post(
        reverse("account_login"), {"login": "a@example.com", "password": "x"}
    )  # pragma: allowlist secret

    assert response.status_code == 403
    assert COOKIE_PHRASE in response.content.decode()


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("reason", "details_count"),
    [
        (csrf.REASON_NO_CSRF_COOKIE, 4),
        (csrf.REASON_NO_REFERER, 0),
        (csrf.REASON_CSRF_TOKEN_MISSING, 0),
    ],
)
def test_csrf_failure_browser_steps_only_for_missing_cookie(
    mock_site_context, reason: str, details_count: int
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, reason)

    details = html.fromstring(response.content.decode()).xpath("//details")
    assert len(details) == details_count


@pytest.mark.django_db
def test_csrf_failure_cookie_page_browser_sections_link_to_vendor_help(
    mock_site_context,
) -> None:
    request = RequestFactory().post("/accounts/login/")

    response = csrf_failure(request, csrf.REASON_NO_CSRF_COOKIE)

    document = html.fromstring(response.content.decode())
    assert len(document.xpath("//details/summary")) == 4
    assert len(document.xpath("//details//a[starts-with(@href, 'https://')]")) == 4
