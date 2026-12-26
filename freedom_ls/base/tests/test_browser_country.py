import pytest

from freedom_ls.base.browser_country import browser_country

COUNTRIES = frozenset({"DE", "FR", "GB", "TW", "ZA"})


@pytest.mark.parametrize(
    ("header", "expected"),
    [
        ("en-ZA", "ZA"),
        ("en-GB,en;q=0.9", "GB"),
        ("en, fr-FR;q=0.8", "FR"),
        ("fr-FR;q=0.5, de-DE;q=0.9", "DE"),
        ("en-ZA;q=0, fr-FR;q=0.5", "FR"),
        ("zh-Hant-TW", "TW"),
        ("es-419", None),
        ("en", None),
        ("*", None),
        ("", None),
        ("en-001", None),
        (";;;,=", None),
        ("en-ZA;q=banana", None),
    ],
)
def test_browser_country_reads_the_country_an_accept_language_header_prefers(
    header: str, expected: str | None
) -> None:
    assert browser_country(header, COUNTRIES) == expected


def test_browser_country_passes_over_a_country_that_is_not_on_offer() -> None:
    assert browser_country("en-US, fr-FR;q=0.5", COUNTRIES) == "FR"
