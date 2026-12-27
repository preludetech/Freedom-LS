"""Users for tests, made through `get_user_model()`."""

from __future__ import annotations

from uuid import uuid4

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.sites.models import Site
from django.utils import timezone


def create_user_on(
    site: Site,
    *,
    email: str | None = None,
    is_staff: bool = False,
    is_superuser: bool = False,
) -> AbstractBaseUser:
    """A user on `site`, for tests in apps that may not use the accounts app's factories.

    The password is the email address. Without an `email`, each call makes its own.
    """
    email = email or f"user-{uuid4().hex}@example.com"
    user = get_user_model()(
        email=email,
        is_staff=is_staff,
        is_superuser=is_superuser,
        # A fresh value keeps a test client's first request inside the write
        # interval, so it costs the same queries as the requests after it.
        last_active=timezone.now(),
    )
    # Set here: there may be no ambient site for the model to take it from.
    user.site = site
    user.set_password(email)
    user.save()
    return user
