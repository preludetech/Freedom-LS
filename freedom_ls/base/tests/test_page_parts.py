import pytest

from freedom_ls.base.page_parts import parts_for, register_page_part, use_page_parts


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


def test_swapped_parts_are_listed_in_the_order_given_then_restored() -> None:
    register_page_part("test_swap", "original.html", 10, app="freedom_ls.base")
    register_page_part("test_swap_other", "other.html", 10, app="freedom_ls.base")

    with use_page_parts(
        "test_swap",
        [("b.html", "freedom_ls.base"), ("a.html", "freedom_ls.base")],
    ):
        assert parts_for("test_swap") == ["b.html", "a.html"]
        assert parts_for("test_swap_other") == ["other.html"]

    assert parts_for("test_swap") == ["original.html"]


def test_swapped_parts_are_restored_when_the_block_raises() -> None:
    register_page_part("test_swap_raise", "original.html", 10, app="freedom_ls.base")

    with pytest.raises(RuntimeError), use_page_parts("test_swap_raise", []):
        raise RuntimeError

    assert parts_for("test_swap_raise") == ["original.html"]
