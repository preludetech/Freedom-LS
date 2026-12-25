"""A registration form nobody has filled in, named by dotted path in a site's policy."""

from django import forms

from freedom_ls.accounts.models import User


class AlwaysIncompleteForm(forms.Form):
    @classmethod
    def applies_to(cls, user: User) -> bool:
        return True

    @classmethod
    def is_complete(cls, user: User) -> bool:
        return False

    def save(self, user: User) -> None:
        pass
