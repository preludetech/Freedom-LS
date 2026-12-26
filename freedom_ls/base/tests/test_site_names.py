from freedom_ls.base.site_names import own_names


def test_a_name_with_a_space_gives_the_hyphenated_and_the_joined_form():
    assert own_names("Acme Academy") == {"acme-academy", "acmeacademy"}


def test_an_empty_name_gives_no_forms():
    assert own_names("") == frozenset()
