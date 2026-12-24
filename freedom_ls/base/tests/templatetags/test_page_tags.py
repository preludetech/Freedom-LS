import pytest

from django.template import Context, Template

from freedom_ls.base.page_links import register_page_link

pytestmark = pytest.mark.urls("freedom_ls.base.tests.page_link_urls")


def render(source: str) -> str:
    return Template("{% load page_tags %}" + source).render(Context())


def test_tag_resolves_a_registered_name_with_its_arguments() -> None:
    register_page_link("test_tag_thing", "page_link_thing")

    html = render("{% page_link 'test_tag_thing' thing='lamp' as url %}[{{ url }}]")

    assert html == "[/things/lamp/]"


@pytest.mark.parametrize("name", ["test_tag_unregistered", "test_tag_unserved"])
def test_tag_is_empty_for_a_name_with_no_page(name: str) -> None:
    register_page_link("test_tag_unserved", "page_link_absent")

    html = render(f"{{% page_link '{name}' as url %}}[{{{{ url }}}}]")

    assert html == "[]"
