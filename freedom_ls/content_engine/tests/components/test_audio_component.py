"""Tests for the c-audio component rendered through the markdown pipeline."""

from __future__ import annotations

import lxml.html
import pytest

from django.urls import reverse

from freedom_ls.content_engine.factories import FileFactory
from freedom_ls.content_engine.models import File
from freedom_ls.content_engine.tests.components.helpers import (
    audio_file,
    content_errors,
    render,
    render_tree,
)

pytestmark = pytest.mark.django_db


def _respelling(tree: lxml.html.HtmlElement) -> lxml.html.HtmlElement:
    (element,) = tree.xpath("//*[@*[name()='x-bind:id']=\"$id('audio-respelling')\"]")
    return element


class TestResolvedAudioFile:
    def test_renders_label_and_playback_hooks(self, mock_site_context: object) -> None:
        file_obj = audio_file("audio/bravo.mp3")

        html = render('<c-audio src="audio/bravo.mp3" label="Bravo"></c-audio>')

        assert "Bravo" in html
        assert 'x-data="audioFile"' in html
        assert 'aria-label="Play pronunciation of Bravo"' in html
        assert 'x-bind:aria-pressed="playing"' in html
        redirect = reverse("content_engine:audio_file", args=[file_obj.pk])
        assert f'data-src="{redirect}"' in html

    def test_src_label_and_respelling_survive_sanitising(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        html = render(
            '<c-audio src="audio/bravo.mp3" label="Bravo" respelling="BRAH VOH">'
            "</c-audio>"
        )

        assert "Bravo" in html
        assert "BRAH VOH" in html
        assert "data-src=" in html

    def test_unlisted_attribute_is_stripped(self, mock_site_context: object) -> None:
        audio_file("audio/bravo.mp3")

        html = render(
            '<c-audio src="audio/bravo.mp3" label="Bravo" onclick="alert(1)"></c-audio>'
        )

        assert "onclick" not in html


class TestRespelling:
    def test_respelling_renders_and_describes_the_button(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        html = render(
            '<c-audio src="audio/bravo.mp3" label="Bravo" respelling="BRAH VOH">'
            "</c-audio>"
        )

        assert "BRAH VOH" in html
        assert "x-id=\"['audio-respelling']\"" in html
        assert "x-bind:id=\"$id('audio-respelling')\"" in html
        assert "x-bind:aria-describedby=\"$id('audio-respelling')\"" in html

    def test_two_widgets_on_one_file_share_no_server_rendered_id(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        html = render(
            '<c-audio src="audio/bravo.mp3" label="Bravo" respelling="BRAH VOH">'
            "</c-audio>\n\n"
            '<c-audio src="audio/bravo.mp3" label="bravo" respelling="brah-voh">'
            "</c-audio>"
        )

        assert ' id="audio-respelling' not in html
        assert html.count("x-bind:id=\"$id('audio-respelling')\"") == 2

    def test_no_respelling_renders_no_respelling_element_or_description(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        html = render('<c-audio src="audio/bravo.mp3" label="Bravo"></c-audio>')

        assert "audio-respelling" not in html
        assert 'x-bind:aria-describedby="null"' in html


class TestErrorLine:
    def test_status_line_is_always_rendered_and_its_text_follows_failure(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        tree = render_tree('<c-audio src="audio/bravo.mp3" label="Bravo"></c-audio>')

        (status,) = tree.xpath("//p[@role='status']")
        assert status.get("x-text").startswith("failed ?")
        assert status.get("x-show") is None


class TestAuthorMistakes:
    def test_missing_file_renders_a_red_box_naming_the_src(
        self, mock_site_context: object
    ) -> None:
        tree = render_tree('<c-audio src="audio/nope.mp3" label="Nope"></c-audio>')

        (box,) = content_errors(tree)
        assert box.get("data-fault") == "audio-not-found"
        assert "audio/nope.mp3" in box.text_content()
        assert not tree.xpath("//*[@x-data]")

    def test_non_audio_file_renders_a_red_box_naming_the_src(
        self, mock_site_context: object
    ) -> None:
        FileFactory(file_path="notes.txt", file_type=File.FileType.OTHER)

        tree = render_tree('<c-audio src="notes.txt" label="Notes"></c-audio>')

        (box,) = content_errors(tree)
        assert box.get("data-fault") == "audio-not-found"
        assert "notes.txt" in box.text_content()
        assert not tree.xpath("//*[@x-data]")

    def test_empty_label_renders_a_red_box_naming_the_src(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        tree = render_tree('<c-audio src="audio/bravo.mp3"></c-audio>')

        (box,) = content_errors(tree)
        assert box.get("data-fault") == "audio-missing-label"
        assert "audio/bravo.mp3" in box.text_content()
        assert not tree.xpath("//*[@x-data]")


class TestInsideGrid:
    def test_playback_attributes_survive_inside_a_grid(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        html = render(
            '<c-grid columns="2">\n\n'
            '<c-audio src="audio/bravo.mp3" label="Bravo"></c-audio>\n\n'
            "</c-grid>"
        )

        assert 'x-data="audioFile"' in html
        assert 'x-on:click="toggle"' in html
        assert "data-src=" in html


class TestSymbol:
    def test_symbol_renders_a_tile_hidden_from_screen_readers(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/november.mp3")

        tree = render_tree(
            '<c-audio src="audio/november.mp3" label="November" symbol="N"></c-audio>'
        )

        (tile,) = tree.xpath("//span[@aria-hidden='true']")
        assert tile.text_content() == "N"

    def test_no_symbol_renders_no_tile(self, mock_site_context: object) -> None:
        audio_file("audio/november.mp3")

        tree = render_tree(
            '<c-audio src="audio/november.mp3" label="November"></c-audio>'
        )

        assert tree.xpath("//span[@aria-hidden='true']") == []


class TestRespellingStress:
    def test_stressed_syllable_is_emphasised_and_the_text_reads_as_authored(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/november.mp3")

        tree = render_tree(
            '<c-audio src="audio/november.mp3" label="November" '
            'respelling="no-VEM-ber"></c-audio>'
        )

        respelling = _respelling(tree)
        assert respelling.text_content() == "no-VEM-ber"
        assert respelling.xpath(".//strong/text()") == ["VEM"]

    def test_respelling_all_in_capitals_emphasises_nothing(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        tree = render_tree(
            '<c-audio src="audio/bravo.mp3" label="Bravo" respelling="BRAH VOH">'
            "</c-audio>"
        )

        respelling = _respelling(tree)
        assert respelling.text_content() == "BRAH VOH"
        assert respelling.xpath(".//strong") == []


class TestPlaybackIcons:
    def test_playing_state_shows_the_audio_playing_icon(
        self, mock_site_context: object
    ) -> None:
        audio_file("audio/bravo.mp3")

        tree = render_tree('<c-audio src="audio/bravo.mp3" label="Bravo"></c-audio>')

        icon = tree.xpath("//button//span[@x-show='playing']//svg/@data-icon")
        assert icon == ["audio_playing"]
