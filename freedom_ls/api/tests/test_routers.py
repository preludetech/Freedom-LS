from freedom_ls.api.routers import router


def test_routes_end_in_a_trailing_slash():
    assert [route.pattern.regex.pattern for route in router.urls[:2]] == [
        r"^users/$",
        r"^users/(?P<pk>[^/.]+)/$",
    ]
