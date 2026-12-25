"""Password validator settings pinned by tests, whatever the ambient settings hold."""

from django.forms import BaseForm

# The similarity check against the email address is the behaviour under test,
# so only that validator is switched on.
EMAIL_SIMILARITY_VALIDATORS: list[dict[str, object]] = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {"user_attributes": ("email",)},
    },
]


def similar_attributes(form: BaseForm) -> list[str]:
    """The attribute each password_too_similar refusal of password1 names."""
    return [
        str(error.params["verbose_name"])
        for error in form.errors.as_data().get("password1", [])
        if error.code == "password_too_similar" and error.params
    ]
