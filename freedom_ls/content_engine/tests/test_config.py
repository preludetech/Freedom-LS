"""Tests for content_engine per-app config overrides."""

from __future__ import annotations

from django.test import override_settings

from freedom_ls.content_engine.config import config


def test_content_media_storage_alias_reads_project_override() -> None:
    with override_settings(CONTENT_MEDIA_STORAGE_ALIAS="courseware"):
        assert config.CONTENT_MEDIA_STORAGE_ALIAS == "courseware"


def test_article_byline_settings_read_project_override() -> None:
    with override_settings(ARTICLE_SHOW_DATE=False, ARTICLE_SHOW_AUTHOR=False):
        assert config.ARTICLE_SHOW_DATE is False
        assert config.ARTICLE_SHOW_AUTHOR is False
