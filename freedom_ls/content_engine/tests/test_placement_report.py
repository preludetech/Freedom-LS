from __future__ import annotations

from freedom_ls.content_engine.placement_report import (
    register_report_noun,
    report_nouns,
    use_report_nouns,
)

_STUB = ("freedom_ls_content_engine.Stub", "stub(s)")


def test_a_pair_registered_twice_is_reported_once_before_the_own_pair() -> None:
    with use_report_nouns(()):
        own = report_nouns()
        register_report_noun(*_STUB)
        register_report_noun(*_STUB)

        assert report_nouns() == (_STUB, *own)


def test_a_pair_from_an_app_that_is_not_installed_is_left_out() -> None:
    with use_report_nouns(()):
        own = report_nouns()
    with use_report_nouns((("not_installed.Thing", "thing(s)"), _STUB)):
        assert report_nouns() == (_STUB, *own)
