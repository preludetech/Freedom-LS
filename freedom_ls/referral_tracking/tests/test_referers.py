import pytest

from freedom_ls.referral_tracking.models import CAPS
from freedom_ls.referral_tracking.referers import (
    REFERER_LENGTH_CAP,
    normalised_host,
    referer_host,
)

_CAP = CAPS["referer"]


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        ("WWW.Google.COM", "google.com"),
        ("google.com:8443", "google.com"),
        ("google.com.", "google.com"),
        ("wwwx.com", "wwwx.com"),
        ("www.www.x.com", "www.x.com"),
        ("www.", "www"),
        ("[::1]:8080", "::1"),
        ("::1", "::1"),
        ("[::1", "[::1"),
        ("  Example.com  ", "example.com"),
        ("", ""),
        ("google.com.:443", "google.com"),
        ("google.com :443", "google.com"),
        ("münchen.de", "xn--mnchen-3ya.de"),
        ("ü..de", "ü..de"),
        ("[]:80", ""),
    ],
)
def test_normalised_host_reduces_host_to_comparable_form(
    host: str, expected: str
) -> None:
    assert normalised_host(host) == expected


@pytest.mark.parametrize(
    ("referer", "expected"),
    [
        ("https://www.google.com/search?q=x", "google.com"),
        ("http://a.com:abc/", "a.com"),
        ("  http://a.com", "a.com"),
        ("android-app://com.facebook.katana", "com.facebook.katana"),
        ("ftp://a.com/", ""),
        ("http:///x", ""),
        ("http://[::1", ""),
        ("https://www." + "a" * (_CAP - 12), ""),
        ("https://www.google.com/" + "a" * (_CAP - 23), "google.com"),
    ],
)
def test_referer_host_reads_comparable_host_from_raw_referer(
    referer: str, expected: str
) -> None:
    assert referer_host(referer) == expected


def test_referer_length_cap_matches_stored_cap() -> None:
    assert CAPS["referer"] == REFERER_LENGTH_CAP
