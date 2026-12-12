from allauth.account.apps import AccountConfig


class AllauthAccountConfig(AccountConfig):
    """allauth's account app under a group name that differs from FLS's own
    Accounts group in the admin. The name and label stay allauth's, so its
    migrations, permissions and settings are untouched."""

    verbose_name = "Email addresses"
