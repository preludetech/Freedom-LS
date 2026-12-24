from freedom_ls.base.page_parts import parts_for, register_page_part


def test_parts_are_listed_by_their_order() -> None:
    register_page_part("test_ordered", "second.html", 20, app="freedom_ls.base")
    register_page_part("test_ordered", "first.html", 10, app="freedom_ls.base")

    assert parts_for("test_ordered") == ["first.html", "second.html"]


def test_part_registered_twice_is_listed_once() -> None:
    register_page_part("test_twice", "part.html", 10, app="freedom_ls.base")
    register_page_part("test_twice", "part.html", 10, app="freedom_ls.base")

    assert parts_for("test_twice") == ["part.html"]


def test_part_of_an_app_that_is_not_installed_is_left_out() -> None:
    register_page_part("test_absent", "absent.html", 10, app="not_installed")
    register_page_part("test_absent", "present.html", 20, app="freedom_ls.base")

    assert parts_for("test_absent") == ["present.html"]


def test_unknown_place_has_no_parts() -> None:
    assert parts_for("test_nowhere") == []
