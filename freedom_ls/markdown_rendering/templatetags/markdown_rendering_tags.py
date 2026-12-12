from django import template

from freedom_ls.markdown_rendering.markdown_utils import render_inline_markdown

register = template.Library()
register.filter("inline_markdown", render_inline_markdown)
