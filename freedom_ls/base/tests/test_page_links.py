import pytest

from django.urls import NoReverseMatch

from freedom_ls.base.page_links import page_link, register_page_link

pytestmark = pytest.mark.urls("freedom_ls.base.tests.page_link_urls")


def test_name_registered_twice_resolves_with_its_arguments() -> None:
    register_page_link("test_thing", "page_link_thing")
    register_page_link("test_thing", "page_link_thing")

    assert page_link("test_thing", thing="lamp") == "/things/lamp/"


def test_unregistered_name_raises() -> None:
    with pytest.raises(NoReverseMatch):
        page_link("test_unregistered")


def test_unserved_name_raises() -> None:
    register_page_link("test_unserved", "page_link_absent")

    with pytest.raises(NoReverseMatch):
        page_link("test_unserved")
