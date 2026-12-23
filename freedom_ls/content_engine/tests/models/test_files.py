"""Tests for the File model's storage keys and how a content save writes them."""

import tracemalloc
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

from django.contrib.sites.models import Site
from django.core.files.storage import FileSystemStorage

from freedom_ls.content_engine.image_cache import ImageCache
from freedom_ls.content_engine.management.commands.content_save import (
    save_file_to_db,
)
from freedom_ls.content_engine.models import File
from freedom_ls.content_engine.models.files import (
    MEDIA_STEM_MAX,
    content_media_key,
    file_upload_handler,
)


class OverwritingFileSystemStorage(FileSystemStorage):
    """A storage that replaces an object at a taken key instead of renaming the write."""

    def get_available_name(self, name: str, max_length: int | None = None) -> str:
        return name


@pytest.fixture(params=[FileSystemStorage, OverwritingFileSystemStorage])
def media_storage(
    request: pytest.FixtureRequest, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> FileSystemStorage:
    """Put a renaming, then an overwriting, storage behind `File.file`."""
    storage: FileSystemStorage = request.param(location=str(tmp_path / "media"))
    monkeypatch.setattr(File._meta.get_field("file"), "storage", storage)
    return storage


def _save(
    site: Site,
    source: Path,
    name: str,
    written_keys: list[str] | None = None,
) -> None:
    save_file_to_db(source / name, site, source, ImageCache(source), written_keys)


def _stored(name: str) -> File:
    return File.objects.get(file_path=name)


def test_the_key_names_the_pk_and_the_bytes() -> None:
    pk = File._meta.pk.to_python("0b6e2a1c-4f7d-4a8e-9a55-0d5f3a8b9c11")

    key = content_media_key(pk, "logo.png", "abcd1234abcd1234")

    assert key == f"content_engine/logo{pk}-abcd1234abcd1234.png"


def test_a_long_stem_is_capped_in_the_key_and_the_upload_handler() -> None:
    pk = File._meta.pk.to_python("0b6e2a1c-4f7d-4a8e-9a55-0d5f3a8b9c11")
    stem = "x" * 250

    key = content_media_key(pk, f"{stem}.png", "abcd1234abcd1234")

    assert key.startswith(f"content_engine/{'x' * MEDIA_STEM_MAX}{pk}-")
    instance = File(pk=pk)
    assert file_upload_handler(instance, f"{stem}.png") == (
        f"content_engine/{'x' * MEDIA_STEM_MAX}{pk}.png"
    )


@pytest.mark.django_db
def test_a_second_save_of_an_unchanged_file_writes_nothing(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "notes.txt").write_text("first")
    _save(site, source, "notes.txt")
    key = _stored("notes.txt").file.name

    written: list[str] = []
    _save(site, source, "notes.txt", written)

    assert written == []
    assert _stored("notes.txt").file.name == key


@pytest.mark.django_db
def test_a_changed_file_is_served_with_its_new_bytes_and_the_old_object_goes_after_commit(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
    django_capture_on_commit_callbacks: Callable[..., object],
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "notes.txt").write_text("first")
    _save(site, source, "notes.txt")
    old_key = _stored("notes.txt").file.name

    (source / "notes.txt").write_text("second")
    with django_capture_on_commit_callbacks(execute=False) as callbacks:
        _save(site, source, "notes.txt")
    new_key = _stored("notes.txt").file.name

    assert new_key != old_key
    with media_storage.open(new_key) as stored:
        assert stored.read() == b"second"
    assert media_storage.exists(old_key)
    for callback in callbacks:
        callback()
    assert not media_storage.exists(old_key)


@pytest.mark.django_db
def test_a_255_character_file_name_saves_and_its_second_save_writes_nothing(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    name = "n" * 251 + ".txt"
    (source / name).write_text("long")
    _save(site, source, name)
    key = _stored(name).file.name

    written: list[str] = []
    _save(site, source, name, written)

    assert written == []
    assert _stored(name).file.name == key
    assert len(key) <= 255


@pytest.mark.django_db
def test_an_object_already_at_the_new_key_is_reused_when_its_size_matches(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "notes.txt").write_text("same")
    _save(site, source, "notes.txt")
    key = _stored("notes.txt").file.name
    File.objects.filter(file_path="notes.txt").update(file="")

    written: list[str] = []
    _save(site, source, "notes.txt", written)

    assert written == []
    assert _stored("notes.txt").file.name == key


@pytest.mark.django_db
def test_an_object_of_the_wrong_size_at_the_new_key_is_replaced(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "notes.txt").write_text("same")
    _save(site, source, "notes.txt")
    key = _stored("notes.txt").file.name
    File.objects.filter(file_path="notes.txt").update(file="")
    with media_storage.open(key, "wb") as stale:
        stale.write(b"partial")

    written: list[str] = []
    _save(site, source, "notes.txt", written)

    assert written == [key]
    with media_storage.open(key) as stored:
        assert stored.read() == b"same"


@pytest.mark.django_db
def test_a_storage_error_deleting_the_old_object_after_commit_does_not_fail_the_save(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    django_capture_on_commit_callbacks: Callable[..., object],
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    (source / "notes.txt").write_text("first")
    _save(site, source, "notes.txt")
    (source / "notes.txt").write_text("second")

    def refuse(name: str) -> None:
        raise OSError("storage unreachable")

    monkeypatch.setattr(media_storage, "delete", refuse)
    with django_capture_on_commit_callbacks(execute=True):
        _save(site, source, "notes.txt")

    with media_storage.open(_stored("notes.txt").file.name) as stored:
        assert stored.read() == b"second"


@pytest.fixture
def traced_memory() -> Iterator[None]:
    tracemalloc.start()
    yield
    tracemalloc.stop()


@pytest.mark.django_db
def test_a_large_file_is_saved_without_being_held_in_memory(
    site: Site,
    mock_site_context: object,
    media_storage: FileSystemStorage,
    tmp_path: Path,
    traced_memory: None,
) -> None:
    source = tmp_path / "src"
    source.mkdir()
    size = 32 * 1024 * 1024
    with open(source / "archive.zip", "wb") as large:
        large.truncate(size)

    tracemalloc.reset_peak()
    _save(site, source, "archive.zip")
    _, peak = tracemalloc.get_traced_memory()

    assert media_storage.size(_stored("archive.zip").file.name) == size
    assert peak < size / 4
