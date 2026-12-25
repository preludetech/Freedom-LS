from freedom_ls.api.scopes import ApiScope


def _has_description(scope: ApiScope) -> bool:
    try:
        return scope.description != ""
    except KeyError:
        return False


def test_every_api_scope_has_a_description():
    undescribed = [scope.value for scope in ApiScope if not _has_description(scope)]

    assert undescribed == []
