"""Tests for get_unique_slug."""

import pytest

from django.db.models import SlugField

from freedom_ls.site_aware_models.slugs import get_unique_slug
from freedom_ls.site_aware_models.tests.admin_export_stubs import StubSluggedRow
from freedom_ls.tests.factories import SiteFactory


def _slug_length() -> int:
    field = StubSluggedRow._meta.get_field("slug")
    assert isinstance(field, SlugField)
    assert field.max_length is not None
    return field.max_length


@pytest.mark.django_db
class TestGetUniqueSlug:
    def test_base_slug_returned_when_no_collision(self, mock_site_context) -> None:
        result = get_unique_slug(StubSluggedRow, mock_site_context, "new-row")

        assert result == "new-row"

    def test_suffix_appended_on_collision(self, mock_site_context) -> None:
        StubSluggedRow.objects.create(slug="existing-row")

        result = get_unique_slug(StubSluggedRow, mock_site_context, "existing-row")

        assert result == "existing-row-2"

    def test_suffix_increments_past_multiple_collisions(
        self, mock_site_context
    ) -> None:
        StubSluggedRow.objects.create(slug="existing-row")
        StubSluggedRow.objects.create(slug="existing-row-2")

        result = get_unique_slug(StubSluggedRow, mock_site_context, "existing-row")

        assert result == "existing-row-3"

    def test_existing_uuid_excluded_from_collision_check(
        self, mock_site_context
    ) -> None:
        row = StubSluggedRow.objects.create(slug="my-row")

        result = get_unique_slug(
            StubSluggedRow, mock_site_context, "my-row", existing_uuid=str(row.id)
        )

        assert result == "my-row"

    def test_invalid_existing_uuid_is_ignored(self, mock_site_context) -> None:
        StubSluggedRow.objects.create(slug="my-row")

        result = get_unique_slug(
            StubSluggedRow, mock_site_context, "my-row", existing_uuid="not-a-uuid"
        )

        assert result == "my-row-2"

    def test_collision_detected_on_a_non_ambient_site(self, mock_site_context) -> None:
        """A caller may legitimately pass a site other than the ambient one.

        Without the _base_manager fix, SiteAwareManager ANDs the ambient site
        onto the query, so `site=<ambient> AND site=<other>` is never true and
        every candidate slug looks free — the collision on the foreign site
        would go undetected.
        """
        other_site = SiteFactory()
        StubSluggedRow.objects.create(slug="shared-slug", site=other_site)

        result = get_unique_slug(StubSluggedRow, other_site, "shared-slug")

        assert result == "shared-slug-2"

    def test_a_long_base_is_cut_to_the_slug_field_length(
        self, mock_site_context
    ) -> None:
        max_length = _slug_length()

        result = get_unique_slug(
            StubSluggedRow, mock_site_context, "a" * (max_length + 50)
        )

        assert result == "a" * max_length

    def test_a_numbered_slug_fits_the_slug_field_length(
        self, mock_site_context
    ) -> None:
        max_length = _slug_length()
        StubSluggedRow.objects.create(slug="a" * max_length)

        result = get_unique_slug(StubSluggedRow, mock_site_context, "a" * max_length)

        assert result == "a" * (max_length - 2) + "-2"

    def test_a_cut_does_not_leave_a_trailing_hyphen(self, mock_site_context) -> None:
        max_length = _slug_length()
        base = "a" * (max_length - 1) + "-b"

        result = get_unique_slug(StubSluggedRow, mock_site_context, base)

        assert result == "a" * (max_length - 1)
