"""What this app's tests share."""

from typing import cast

from django import forms
from django.test import Client
from django.urls import reverse

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.factories import LearnerFactory


def section_url() -> str:
    return reverse("accounts:account_profile", kwargs={"path_string": "public-profile"})


def signed_in_learner(client: Client) -> User:
    user = cast(User, UserFactory(first_name="Ada", last_name="Lovelace"))
    LearnerFactory(user=user)
    client.force_login(user)
    return user


class AlwaysIncompleteForm(forms.Form):
    """A registration form nobody has filled in, named by dotted path in a
    site's signup policy."""

    @classmethod
    def applies_to(cls, user: User) -> bool:
        return True

    @classmethod
    def is_complete(cls, user: User) -> bool:
        return False

    def save(self, user: User) -> None:
        pass
