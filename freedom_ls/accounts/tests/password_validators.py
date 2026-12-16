"""Password validator settings pinned by tests, whatever the ambient settings hold."""

# The similarity check against the email address is the behaviour under test,
# so only that validator is switched on.
EMAIL_SIMILARITY_VALIDATORS: list[dict[str, object]] = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
        "OPTIONS": {"user_attributes": ("email",)},
    },
]
