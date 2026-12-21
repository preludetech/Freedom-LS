"""The password rules the configured validators state."""

from __future__ import annotations

from django.test.utils import override_settings

from freedom_ls.base.templatetags.password_tags import (
    password_rule_texts,
    password_rules,
)

MINIMUM_LENGTH_VALIDATORS: list[dict[str, object]] = [
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 10},
    },
]


@override_settings(AUTH_PASSWORD_VALIDATORS=MINIMUM_LENGTH_VALIDATORS)
def test_the_rules_are_each_validators_help_text() -> None:
    (rule,) = password_rule_texts()
    assert "at least 10 characters" in rule
    assert password_rules() == [rule]


@override_settings(AUTH_PASSWORD_VALIDATORS=[])
def test_there_are_no_rules_without_validators() -> None:
    assert password_rule_texts() == []
    assert password_rules() == []
