from typing import cast

from django import template
from django.template import Context, Template
from django.urls import NoReverseMatch
from django.utils.html import format_html_join
from django.utils.safestring import SafeString

from freedom_ls.base import page_links
from freedom_ls.base.page_parts import parts_for

register = template.Library()


@register.simple_tag
def page_link(name: str, **kwargs: object) -> str:
    """The URL of the page called `name`, or "" where there is no such page."""
    try:
        return page_links.page_link(name, **kwargs)
    except NoReverseMatch:
        return ""


@register.simple_tag(takes_context=True)
def page_parts(context: Context, place: str) -> SafeString:
    """The parts registered for `place`, each rendered with the page's context."""
    # A tag only runs while a template renders, so the context holds it.
    engine = cast("Template", context.template).engine

    def render(template_name: str) -> SafeString:
        # As `{% include %}` does, keep what a part sets to that part.
        with context.push():
            return engine.get_template(template_name).render(context)

    return format_html_join("", "{}", ((render(name),) for name in parts_for(place)))
