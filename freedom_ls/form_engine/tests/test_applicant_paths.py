"""The select_related paths from a sitting to whoever applied with it."""

from __future__ import annotations

from freedom_ls.form_engine.applicant_paths import (
    applicant_paths,
    register_applicant_path,
    use_applicant_paths,
)


def test_a_path_registered_twice_is_listed_once():
    with use_applicant_paths([]):
        register_applicant_path("application__person", app="freedom_ls.form_engine")
        register_applicant_path("application__person", app="freedom_ls.form_engine")

        assert applicant_paths() == ("application__person",)


def test_a_path_from_an_app_that_is_not_installed_is_left_out():
    with use_applicant_paths(
        [
            ("absent__person", "freedom_ls.not_installed"),
            ("application__person", "freedom_ls.form_engine"),
        ]
    ):
        assert applicant_paths() == ("application__person",)
