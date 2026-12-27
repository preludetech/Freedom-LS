from collections.abc import Iterator

import pytest

from django.urls import NoReverseMatch

from freedom_ls.base.page_links import page_link, register_page_link, use_page_links

pytestmark = pytest.mark.urls("freedom_ls.base.tests.page_link_urls")


@pytest.fixture(autouse=True)
def _own_page_links() -> Iterator[None]:
    """Keep the names a test registers out of the process's registry."""
    with use_page_links({}):
        yield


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


def test_use_page_links_swaps_the_registry_and_restores_it() -> None:
    register_page_link("test_outer", "page_link_thing")

    with use_page_links({"test_inner": "page_link_thing"}):
        assert page_link("test_inner", thing="cup") == "/things/cup/"
        with pytest.raises(NoReverseMatch):
            page_link("test_outer", thing="cup")

    assert page_link("test_outer", thing="lamp") == "/things/lamp/"
    with pytest.raises(NoReverseMatch):
        page_link("test_inner", thing="lamp")


def test_use_page_links_restores_the_registry_when_its_body_raises() -> None:
    register_page_link("test_outer", "page_link_thing")

    with pytest.raises(RuntimeError), use_page_links({}):
        raise RuntimeError

    assert page_link("test_outer", thing="lamp") == "/things/lamp/"
