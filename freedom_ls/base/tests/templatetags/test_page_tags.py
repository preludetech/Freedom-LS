from collections.abc import Iterator

import pytest

from django.conf import LazySettings
from django.template import Context, Template

from freedom_ls.base.page_links import register_page_link, use_page_links
from freedom_ls.base.page_parts import register_page_part

pytestmark = pytest.mark.urls("freedom_ls.base.tests.page_link_urls")


@pytest.fixture(autouse=True)
def _own_page_links() -> Iterator[None]:
    """Keep the names a test registers out of the process's registry."""
    with use_page_links({}):
        yield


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


@pytest.fixture
def part_templates(settings: LazySettings) -> None:
    """Serve throwaway part templates from memory."""
    templates = {
        "test_greeting.html": "<b>{{ who }}</b>",
        "test_alias.html": "{% with 'x' as unused %}[{{ who }}]{% endwith %}",
        "test_setter.html": "{% firstof who as leaked %}",
        "test_reader.html": "({{ leaked }})",
    }
    settings.TEMPLATES = [
        {
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "OPTIONS": {
                "loaders": [("django.template.loaders.locmem.Loader", templates)],
                "libraries": {"page_tags": "freedom_ls.base.templatetags.page_tags"},
            },
        }
    ]


def register_parts(place: str, *template_names: str) -> None:
    for order, name in enumerate(template_names):
        register_page_part(place, name, order, app="freedom_ls.base")


def test_parts_render_in_order_with_the_context_of_the_page(
    part_templates: None,
) -> None:
    register_parts("test_tag_order", "test_greeting.html", "test_alias.html")

    source = "{% load page_tags %}{% page_parts 'test_tag_order' %}"
    html = Template(source).render(Context({"who": "<Ada>"}))

    assert html == "<b>&lt;Ada&gt;</b>[&lt;Ada&gt;]"


def test_a_variable_a_part_sets_stays_in_that_part(part_templates: None) -> None:
    register_parts("test_tag_scope", "test_setter.html", "test_reader.html")

    source = "{% load page_tags %}{% page_parts 'test_tag_scope' %}{{ leaked }}"
    html = Template(source).render(Context({"who": "Ada"}))

    assert html == "()"


def test_unknown_place_renders_nothing() -> None:
    assert render("[{% page_parts 'test_tag_nowhere' %}]") == "[]"
