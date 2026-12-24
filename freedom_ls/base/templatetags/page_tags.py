from django import template
from django.urls import NoReverseMatch

from freedom_ls.base import page_links

register = template.Library()


@register.simple_tag
def page_link(name: str, **kwargs: object) -> str:
    """The URL of the page called `name`, or "" where there is no such page."""
    try:
        return page_links.page_link(name, **kwargs)
    except NoReverseMatch:
        return ""
