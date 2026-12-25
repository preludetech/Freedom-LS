from __future__ import annotations

from django.test import override_settings

from freedom_ls.tiktok_pixel.checks import check_tiktok_pixel_needs_visitor_country


@override_settings(TIKTOK_PIXEL_ID="123", VISITOR_COUNTRY_HEADER=None)
def test_pixel_id_without_visitor_country_header_returns_w001() -> None:
    warnings = check_tiktok_pixel_needs_visitor_country(None)

    assert [warning.id for warning in warnings] == ["freedom_ls_tiktok_pixel.W001"]


@override_settings(TIKTOK_PIXEL_ID="123", VISITOR_COUNTRY_HEADER="X-Visitor-Country")
def test_pixel_id_with_visitor_country_header_returns_no_warnings() -> None:
    warnings = check_tiktok_pixel_needs_visitor_country(None)

    assert warnings == []


@override_settings(TIKTOK_PIXEL_ID=None, VISITOR_COUNTRY_HEADER=None)
def test_no_pixel_id_returns_no_warnings() -> None:
    warnings = check_tiktok_pixel_needs_visitor_country(None)

    assert warnings == []
