from django.template import Context, Template


def test_learning_duration_text_filter_is_available_to_templates() -> None:
    rendered = Template(
        "{% load learning_time_tags %}{{ seconds|learning_duration_text }}"
    ).render(Context({"seconds": 125}))

    assert rendered == "2 minutes 5 seconds"
