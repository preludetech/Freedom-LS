from __future__ import annotations

import json
import re
from collections.abc import Callable
from datetime import date, timedelta
from decimal import Decimal

import pytest
import time_machine

from django.contrib.sites.models import Site
from django.test import Client
from django.urls import reverse

from freedom_ls.content_engine.factories import ArticleFactory
from freedom_ls.content_engine.models import Article, Course, CourseVisibility
from freedom_ls.course_access.tests.stand_in_backends import STAND_IN_GATED_ACCESS_TYPE
from freedom_ls.tests.retire import retire

# Tests for basic SEO / discoverability.
#
# Covers:
# - <meta name="description"> on catalogue and detail pages
# - JSON-LD (schema.org/Course) on course detail
# - JSON-LD (schema.org/ItemList) on catalogue
# - sitemap.xml (per-site)
# - robots.txt
#
# The catalogue and course-detail pages are public, so these tests use an
# anonymous client — the same view a search-engine crawler sees.


def _get(url_name: str, **kwargs) -> str:
    """GET a URL as an anonymous visitor and return the decoded response body."""
    url = reverse(url_name, **kwargs)
    response = Client().get(url)
    assert response.status_code == 200
    return response.content.decode()


def _extract_meta_description(body: str) -> str:
    """Pull the content attribute of the first <meta name="description"> tag."""
    match = re.search(r'<meta\s+name="description"\s+content="([^"]*)"', body)
    if not match:
        match = re.search(r'<meta\s+content="([^"]*)"\s+name="description"', body)
    assert match, "no <meta name='description'> tag found in response"
    return match.group(1)


def _extract_json_ld(body: str, script_id: str) -> dict:
    """Extract and parse the JSON inside <script id="<script_id>" type="application/ld+json">."""
    # json_ld_script filter emits: <script id="..." type="application/ld+json">...</script>
    pattern = (
        rf'<script id="{re.escape(script_id)}" '
        r'type="application/ld\+json">(.*?)</script>'
    )
    match = re.search(pattern, body, re.DOTALL)
    assert match, f"no <script id='{script_id}'> JSON-LD block found"
    parsed: dict = json.loads(match.group(1))
    return parsed


@pytest.mark.django_db
def test_catalogue_page_describes_itself_and_lists_its_courses_as_json_ld(
    mock_site_context, course_with_topic
):
    """The all-courses page overrides the base template's generic description with
    one of its own that names the site."""
    course_with_topic(slug="alpha-course")

    body = _get("learner_interface:courses")

    assert mock_site_context.name in _extract_meta_description(body)
    data = _extract_json_ld(body, "catalogue-jsonld")
    assert data["@type"] == "ItemList"
    assert data["@context"] == "https://schema.org"
    item_urls = [item.get("url", "") for item in data.get("itemListElement", [])]
    assert any("alpha-course" in url for url in item_urls)


@pytest.mark.django_db
def test_catalogue_canonical_url_drops_campaign_parameters(mock_site_context):
    """A page behind many utm_* strings canonicalises to one indexable URL.

    The block defaults live in `_base.html` and are covered in
    freedom_ls/base/tests/test_head_metadata.py; this is the end-to-end check
    through a real request.
    """
    url = reverse("learner_interface:courses")
    response = Client().get(url, {"utm_source": "newsletter", "utm_medium": "email"})
    assert response.status_code == 200
    body = response.content.decode()

    match = re.search(r'<link rel="canonical" href="([^"]*)"', body)
    assert match, "no canonical link found"
    assert match.group(1) == f"http://testserver{url}"


@pytest.mark.django_db
def test_course_detail_takes_its_descriptions_from_the_description_field(
    mock_site_context, course_with_topic
):
    course = course_with_topic(description="Hands-on Python course.", subtitle="")

    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})

    assert _extract_meta_description(body) == "Hands-on Python course."
    data = _extract_json_ld(body, "course-jsonld")
    assert data.get("description") == "Hands-on Python course."


@pytest.mark.django_db
def test_course_detail_falls_back_to_subtitle_when_no_description(
    mock_site_context, course_with_topic
):
    """Detail page uses course.subtitle when description is empty."""
    course = course_with_topic(description="", subtitle="Learn fast, learn well.")
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    assert _extract_meta_description(body) == "Learn fast, learn well."


@pytest.mark.django_db
def test_course_detail_falls_back_to_site_default_when_no_description_or_subtitle(
    mock_site_context, course_with_topic
):
    """Detail page uses a built-in fallback when description and subtitle are empty."""
    course = course_with_topic(description="", subtitle="")

    response = Client().get(
        reverse("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    )

    fallback = response.context["meta_description"]
    assert fallback
    assert _extract_meta_description(response.content.decode()) == fallback


@pytest.mark.django_db
def test_course_detail_json_ld_for_a_course_with_nothing_optional_set(
    mock_site_context, course_with_topic
):
    """A free course with no difficulty, duration, learning outcomes or price."""
    course = course_with_topic(slug="my-test-course")

    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})

    data = _extract_json_ld(body, "course-jsonld")
    assert data["@type"] == "Course"
    assert data["@context"] == "https://schema.org"
    assert data["name"] == course.title
    assert "my-test-course" in data["url"]
    assert data["isAccessibleForFree"] is True
    absent = {
        "provider",
        "image",
        "author",
        "courseCode",
        "educationalLevel",
        "timeRequired",
        "teaches",
        "offers",
    }
    assert absent & data.keys() == set()


@pytest.mark.django_db
def test_course_detail_json_ld_gated_course_is_not_accessible_for_free(
    stand_in_gated_backend, mock_site_context, course_with_topic
):
    """A gated course has isAccessibleForFree: false in its JSON-LD."""
    course = course_with_topic(
        slug="gated-seo-course",
        access_type=STAND_IN_GATED_ACCESS_TYPE,
    )
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    assert _extract_json_ld(body, "course-jsonld")["isAccessibleForFree"] is False


@pytest.mark.django_db
def test_course_detail_json_ld_includes_educational_level_when_set(
    mock_site_context, course_with_topic
):
    """educationalLevel carries the human-readable difficulty label when set."""
    course = course_with_topic(difficulty="beginner")
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    data = _extract_json_ld(body, "course-jsonld")
    assert data["educationalLevel"] == "Beginner"


@pytest.mark.django_db
def test_course_detail_json_ld_includes_time_required_when_duration_set(
    mock_site_context, course_with_topic
):
    """timeRequired is present and ISO-8601 when estimated_duration is set."""
    course = course_with_topic(estimated_duration=timedelta(hours=1, minutes=30))
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    assert _extract_json_ld(body, "course-jsonld")["timeRequired"] == "PT1H30M"


@pytest.mark.django_db
def test_course_detail_json_ld_includes_teaches_when_learning_outcomes_set(
    mock_site_context, course_with_topic
):
    """teaches carries the course learning outcomes when non-empty."""
    course = course_with_topic(
        learning_outcomes=["Understand variables", "Write functions"]
    )
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    assert _extract_json_ld(body, "course-jsonld")["teaches"] == [
        "Understand variables",
        "Write functions",
    ]


@pytest.mark.django_db
def test_course_detail_json_ld_includes_offer_for_fixed_price(
    mock_site_context, course_with_topic
):
    """A fixed price becomes a schema.org Offer with an exact decimal price."""
    course = course_with_topic(
        price_kind="fixed", price_amount=Decimal("1499.00"), price_currency="ZAR"
    )
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    offers = _extract_json_ld(body, "course-jsonld")["offers"]
    assert offers == {
        "@type": "Offer",
        "price": "1499.00",
        "priceCurrency": "ZAR",
    }


@pytest.mark.django_db
def test_course_detail_json_ld_expired_discount_shows_original_amount_with_no_valid_until(
    mock_site_context, course_with_topic
):
    """A discount past its sale_ends_on renders as the original fixed amount,
    with no priceValidUntil -- the same expiry current_price() applies to the
    visible price.
    """
    course = course_with_topic(
        price_kind="discounted",
        price_amount=Decimal("1499.00"),
        price_sale_amount=Decimal("999.00"),
        price_sale_ends_on=date(2026, 12, 31),
        price_currency="ZAR",
    )
    with time_machine.travel("2027-01-01T00:00:00Z", tick=False):
        body = _get(
            "learner_interface:course_detail", kwargs={"course_slug": course.slug}
        )
    offers = _extract_json_ld(body, "course-jsonld")["offers"]
    assert offers == {
        "@type": "Offer",
        "price": "1499.00",
        "priceCurrency": "ZAR",
    }


@pytest.mark.django_db
def test_course_detail_json_ld_omits_offers_for_on_request_price(
    mock_site_context, course_with_topic
):
    """An on_request price names no offers key -- there is no amount to advertise."""
    course = course_with_topic(price_kind="on_request")
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    assert "offers" not in _extract_json_ld(body, "course-jsonld")


@pytest.mark.django_db
def test_course_detail_json_ld_title_with_closing_script_tag_does_not_break_out(
    mock_site_context, course_with_topic
):
    """A course title containing a literal "</script>" cannot end the JSON-LD
    block early -- the escaped payload keeps it inside the <script> tag.
    """
    course = course_with_topic(title="Intro</script><script>alert(1)</script>")
    body = _get("learner_interface:course_detail", kwargs={"course_slug": course.slug})
    data = _extract_json_ld(body, "course-jsonld")
    assert data["name"] == "Intro</script><script>alert(1)</script>"


@pytest.mark.django_db
def test_sitemap_excludes_a_retired_course(
    mock_site_context: object, course_with_topic: Callable[..., Course]
) -> None:
    course_with_topic(slug="live-course")
    retire(course_with_topic(slug="retired-course"))

    content = Client().get("/sitemap.xml").content.decode()

    assert "live-course" in content
    assert "retired-course" not in content


@pytest.mark.django_db
def test_sitemap_excludes_a_retired_article(mock_site_context: object) -> None:
    ArticleFactory(slug="live-article")
    retired_article: Article = ArticleFactory(slug="retired-article")
    retire(retired_article)

    content = Client().get("/sitemap.xml").content.decode()

    assert "live-article" in content
    assert "retired-article" not in content


@pytest.mark.django_db
def test_sitemap_excludes_other_site_courses(mock_site_context, course_with_topic):
    """sitemap.xml does not include courses from a different site."""
    other_site = Site.objects.create(name="OtherSite", domain="othersite.example.com")

    course_with_topic(slug="current-site-course")
    course_with_topic(slug="other-site-course", site=other_site)

    content = Client().get("/sitemap.xml").content.decode()
    assert "current-site-course" in content
    assert "other-site-course" not in content


@pytest.mark.django_db
def test_sitemap_lists_the_catalogue_and_published_and_coming_soon_courses(
    mock_site_context, course_with_topic
):
    """Coming-soon detail pages are publicly reachable, so they belong in the
    sitemap; hidden courses must never leak their URLs to crawlers."""
    course_with_topic(slug="published-sitemap-course")
    course_with_topic(
        slug="coming-soon-sitemap-course", visibility=CourseVisibility.COMING_SOON
    )
    course_with_topic(slug="hidden-sitemap-course", visibility=CourseVisibility.HIDDEN)

    response = Client().get("/sitemap.xml")

    assert response.status_code == 200
    content = response.content.decode()
    assert f"{reverse('learner_interface:courses')}</loc>" in content
    assert "published-sitemap-course" in content
    assert "coming-soon-sitemap-course" in content
    assert "hidden-sitemap-course" not in content


@pytest.mark.django_db
def test_robots_txt_allows_courses_and_references_the_sitemap(mock_site_context):
    response = Client().get("/robots.txt")

    assert response.status_code == 200
    assert "text/plain" in response.get("Content-Type", "")
    content = response.content.decode()
    assert "Disallow: /courses" not in content
    assert "Sitemap:" in content
    assert "sitemap.xml" in content
