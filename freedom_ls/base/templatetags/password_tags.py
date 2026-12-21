from django import template
from django.contrib.auth.password_validation import password_validators_help_texts

register = template.Library()


def password_rule_texts() -> list[str]:
    """The rules the configured password validators state, empty when none are set."""
    return password_validators_help_texts()


@register.simple_tag
def password_rules() -> list[str]:
    return password_rule_texts()
