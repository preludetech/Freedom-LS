from django.apps import apps

from freedom_ls.accounts.allauth_config import AllauthAccountConfig
from freedom_ls.accounts.apps import AccountsConfig


def test_allauth_account_group_is_named_email_addresses() -> None:
    assert apps.get_app_config("account").verbose_name == "Email addresses"


def test_allauth_account_config_keeps_allauths_name_and_label() -> None:
    config = apps.get_app_config("account")

    assert isinstance(config, AllauthAccountConfig)
    assert (config.name, config.label) == ("allauth.account", "account")


def test_fls_accounts_group_is_named_accounts() -> None:
    config = apps.get_app_config("freedom_ls_accounts")

    assert isinstance(config, AccountsConfig)
    assert config.verbose_name == "Accounts"
