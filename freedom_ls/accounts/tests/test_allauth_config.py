from django.apps import apps

from freedom_ls.accounts.allauth_config import AllauthAccountConfig


def test_allauth_account_config_keeps_allauths_name_and_label() -> None:
    config = apps.get_app_config("account")

    assert isinstance(config, AllauthAccountConfig)
    assert (config.name, config.label) == ("allauth.account", "account")
