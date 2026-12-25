from django.template import Context, Template
from django.test import override_settings


def test_premailer_tag_renders_its_content_with_the_css_inlined():
    template = Template(
        "{% load premailer %}{% premailer %}<style>p { color: red; }</style><p>{{ greeting }}</p>{% endpremailer %}"
    )
    result = template.render(Context({"greeting": "Hello World"}))
    assert "style=" in result
    assert "color" in result
    assert "Hello World" in result


def test_premailer_tag_reads_settings_options():
    with override_settings(PREMAILER_OPTIONS={"remove_classes": True}):
        template = Template(
            '{% load premailer %}{% premailer %}<style>.foo { color: blue; }</style><p class="foo">Hello</p>{% endpremailer %}'
        )
        result = template.render(Context({}))
        assert "class=" not in result
