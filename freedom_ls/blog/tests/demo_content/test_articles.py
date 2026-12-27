"""The public pages for the shipped demo articles.

Marked `fls_internal`: it reads `demo_content/`, which only this repo ships.
"""

from __future__ import annotations

import re

import pytest

from django.test import Client
from django.urls import reverse

from freedom_ls.content_engine.models import Article, File

pytestmark = pytest.mark.fls_internal

IMAGE_FILES = ["images/backyard-drone-flight.jpg", "images/landscape.svg"]
OTHER_PUBLISHED = ["undated-notes", "unsigned-update"]
PUBLISHED = ["getting-started-with-articles", *OTHER_PUBLISHED]


@pytest.mark.django_db
def test_the_hidden_demo_article_returns_404(loaded_demo_content, mock_site_context):
    response = Client().get(
        reverse("blog:article_detail", kwargs={"slug": "hidden-draft"})
    )

    assert response.status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize("slug", OTHER_PUBLISHED)
def test_a_published_demo_article_returns_200(
    loaded_demo_content, mock_site_context, slug
):
    response = Client().get(reverse("blog:article_detail", kwargs={"slug": slug}))

    assert response.status_code == 200


@pytest.mark.django_db
def test_the_index_lists_the_published_demo_articles_with_their_thumbnails(
    site, loaded_demo_content, mock_site_context
):
    response = Client().get(reverse("blog:index"))

    assert response.status_code == 200
    body = response.content.decode()
    assert "Undated notes" in body
    urls = [
        File.objects.get(site=site, file_path__endswith=name).file.url
        for name in IMAGE_FILES
    ]
    assert all(f'src="{url}"' in body for url in urls)


@pytest.mark.django_db
def test_the_sitemap_lists_published_demo_articles_and_not_the_hidden_one(
    loaded_demo_content,
    mock_site_context,
):
    body = Client().get(reverse("sitemap")).content.decode()

    assert all(
        reverse("blog:article_detail", kwargs={"slug": slug}) in body
        for slug in PUBLISHED
    )
    assert reverse("blog:article_detail", kwargs={"slug": "hidden-draft"}) not in body


@pytest.mark.django_db
def test_the_getting_started_article_keeps_its_heading_order_and_shares_its_image(
    loaded_demo_content, mock_site_context
):
    response = Client().get(
        reverse("blog:article_detail", kwargs={"slug": "getting-started-with-articles"})
    )

    assert response.status_code == 200
    body = response.content.decode()
    assert "<h2" in body
    assert "<h3" not in body.split("<h2", 1)[0]
    assert re.search(r'<meta[^>]*property="og:image"', body)
    assert re.search(r'<meta[^>]*content="summary_large_image"', body)


@pytest.mark.django_db
def test_the_mixed_grid_article_shows_a_linked_article_card_title(
    site, loaded_demo_content, mock_site_context
):
    article = Article.objects.get(site=site, slug="getting-started-with-articles")

    rendered = article.rendered_content()

    assert "Undated notes</a>" in rendered
