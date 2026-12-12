from django.template import Context, Template


def test_inline_markdown_filter_renders_bold_unescaped():
    template = Template("{% load markdown_rendering_tags %}{{ text|inline_markdown }}")

    assert template.render(Context({"text": "**x**"})) == "<strong>x</strong>"
