import copy
import re
from datetime import date
from pathlib import Path

import pytest
import pytest_django.fixtures

from django.db import connection
from django.test import Client, override_settings
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from freedom_ls.content_engine.factories import ArticleFactory
from freedom_ls.content_engine.models import Article, ArticleVisibility
from freedom_ls.tests.factories import SiteFactory
from freedom_ls.tests.retire import retire


def _without_csrf_token(content: bytes) -> str:
    """The page embeds a fresh CSRF token per response, so mask it before comparing."""
    return re.sub(
        r"X-CSRFToken&quot;: &quot;[^&]*&quot;|X-CSRFToken\": \"[^\"]*\"",
        "",
        content.decode(),
    )


@pytest.mark.django_db
def test_published_article_renders_for_logged_out_visitor(client, mock_site_context):
    # Arrange
    article = ArticleFactory(
        title="Why we teach",
        subtitle="A short reflection",
        content="Learning is **a practice**.",
    )

    # Act
    response = client.get(reverse("blog:article_detail", kwargs={"slug": article.slug}))

    # Assert
    assert response.status_code == 200
    body = response.content.decode()
    assert "Why we teach" in body
    assert "A short reflection" in body
    assert "<strong>a practice</strong>" in body


@pytest.mark.django_db
def test_hidden_and_unknown_slugs_return_identical_404s(client, mock_site_context):
    # Arrange
    ArticleFactory(slug="secret", visibility=ArticleVisibility.HIDDEN)
    ArticleFactory(slug="open")

    # Act
    hidden = client.get(reverse("blog:article_detail", kwargs={"slug": "secret"}))
    unknown = client.get(reverse("blog:article_detail", kwargs={"slug": "nope"}))
    published = client.get(reverse("blog:article_detail", kwargs={"slug": "open"}))

    # Assert
    assert published.status_code == 200
    assert hidden.status_code == 404
    assert unknown.status_code == 404
    assert _without_csrf_token(hidden.content) == _without_csrf_token(unknown.content)


@pytest.mark.django_db
def test_article_on_another_site_returns_404(client, mock_site_context):
    # Arrange
    other_site = SiteFactory()
    ArticleFactory(slug="elsewhere", site=other_site)
    ArticleFactory(slug="here")

    # Act
    elsewhere = client.get(reverse("blog:article_detail", kwargs={"slug": "elsewhere"}))
    here = client.get(reverse("blog:article_detail", kwargs={"slug": "here"}))

    # Assert
    assert here.status_code == 200
    assert elsewhere.status_code == 404


@pytest.mark.django_db
def test_byline_shows_date_and_author_when_allowed(client, mock_site_context):
    # Arrange
    article = ArticleFactory(
        title="Bylined",
        published_on=date(2026, 3, 9),
        author="Ada Lovelace",
        show_date=True,
        show_author=True,
    )

    # Act
    response = client.get(reverse("blog:article_detail", kwargs={"slug": article.slug}))

    # Assert
    body = response.content.decode()
    assert '<time datetime="2026-03-09">' in body
    assert "Ada Lovelace" in body


@pytest.mark.django_db
def test_byline_is_absent_when_date_and_author_are_hidden(client, mock_site_context):
    # Arrange
    article = ArticleFactory(
        title="Unbylined",
        published_on=date(2026, 3, 9),
        author="Ada Lovelace",
        show_date=False,
        show_author=False,
    )

    # Act
    response = client.get(reverse("blog:article_detail", kwargs={"slug": article.slug}))

    # Assert
    body = response.content.decode()
    assert "Unbylined" in body
    assert "<time" not in body
    assert "Ada Lovelace" not in body


def _get_article_page(client: Client, article: Article) -> str:
    response = client.get(reverse("blog:article_detail", kwargs={"slug": article.slug}))
    assert response.status_code == 200
    return response.content.decode()


def _main_region(body: str) -> str:
    """The rendered <main> element, excluding everything the base template renders outside it.

    Slicing from <main> to the end of the document would include the footer,
    which a project may override with markup of its own, such as a logo image.
    """
    start = body.index("<main")
    end = body.index("</main>", start) + len("</main>")
    return body[start:end]


def _title(body: str) -> str:
    match = re.search(r"<title>(.*?)</title>", body, re.DOTALL)
    assert match, "no <title> tag found"
    return match.group(1).strip()


def _meta(body: str, attr: str, key: str) -> str | None:
    """Content of the first ``<meta {attr}="{key}">`` tag, whichever order its attributes take."""
    for tag in re.findall(r"<meta\b[^>]*>", body):
        if f'{attr}="{key}"' in tag:
            content = re.search(r'content="([^"]*)"', tag)
            assert content, f"meta {key} has no content"
            return content.group(1)
    return None


@pytest.mark.django_db
def test_article_page_title_is_the_article_title(client, mock_site_context):
    # Arrange
    article = ArticleFactory(title="Why we teach")

    # Act
    body = _get_article_page(client, article)

    # Assert
    assert _title(body) == "Why we teach"


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("description", "subtitle", "expected"),
    [
        ("The description", "The subtitle", "The description"),
        ("", "The subtitle", "The subtitle"),
        ("", "", "The title"),
    ],
)
def test_meta_description_falls_back_from_description_to_subtitle_to_title(
    client, mock_site_context, description, subtitle, expected
):
    # Arrange
    article = ArticleFactory(
        title="The title", subtitle=subtitle, description=description
    )

    # Act
    body = _get_article_page(client, article)

    # Assert
    assert _meta(body, "name", "description") == expected
    assert _meta(body, "property", "og:description") == expected


@pytest.mark.django_db
def test_article_page_carries_open_graph_tags(client, mock_site_context):
    # Arrange
    article = ArticleFactory(title="Why we teach", description="A reflection")

    # Act
    body = _get_article_page(client, article)

    # Assert
    assert _meta(body, "property", "og:type") == "article"
    assert _meta(body, "property", "og:title") == "Why we teach"
    assert _meta(body, "property", "og:description") == "A reflection"


@pytest.mark.django_db
def test_published_time_and_author_meta_present_when_shown(client, mock_site_context):
    # Arrange
    article = ArticleFactory(
        published_on=date(2026, 3, 9),
        author="Ada Lovelace",
        show_date=True,
        show_author=True,
    )

    # Act
    body = _get_article_page(client, article)

    # Assert
    assert _meta(body, "property", "article:published_time") == "2026-03-09"
    assert _meta(body, "name", "author") == "Ada Lovelace"


@pytest.mark.django_db
def test_published_time_and_author_meta_absent_when_hidden(client, mock_site_context):
    # Arrange
    article = ArticleFactory(
        title="Quiet",
        published_on=date(2026, 3, 9),
        author="Ada Lovelace",
        show_date=False,
        show_author=False,
    )

    # Act
    body = _get_article_page(client, article)

    # Assert
    assert _meta(body, "property", "og:title") == "Quiet"
    assert _meta(body, "property", "article:published_time") is None
    assert _meta(body, "name", "author") is None


@pytest.mark.django_db
def test_canonical_link_equals_the_article_url_and_no_og_image(
    client, mock_site_context
):
    # Arrange
    article = ArticleFactory()
    path = reverse("blog:article_detail", kwargs={"slug": article.slug})

    # Act
    body = _get_article_page(client, article)

    # Assert
    canonical = re.search(r'<link rel="canonical" href="([^"]*)"', body)
    assert canonical
    assert canonical.group(1).endswith(path)
    assert _meta(body, "property", "og:url") == canonical.group(1)
    assert _meta(body, "name", "twitter:card") == "summary"
    assert _meta(body, "property", "og:image") is None


@pytest.mark.django_db
def test_index_lists_only_published_articles_newest_first(client, mock_site_context):
    # Arrange
    ArticleFactory(title="Oldest", published_on=date(2026, 1, 1))
    ArticleFactory(title="Newest", published_on=date(2026, 3, 1))
    ArticleFactory(title="Middle", published_on=date(2026, 2, 1))
    ArticleFactory(title="Draft", visibility=ArticleVisibility.HIDDEN)

    # Act
    response = client.get(reverse("blog:index"))

    # Assert
    assert response.status_code == 200
    body = response.content.decode()
    assert "Draft" not in body
    assert body.index("Newest") < body.index("Middle") < body.index("Oldest")


@pytest.mark.django_db
def test_index_links_each_title_and_shows_the_description(client, mock_site_context):
    # Arrange
    article = ArticleFactory(title="Why we teach", description="A short reflection")

    # Act
    response = client.get(reverse("blog:index"))

    # Assert
    body = response.content.decode()
    assert f'href="{article.get_absolute_url()}"' in body
    assert "Why we teach" in body
    assert "A short reflection" in body


@pytest.mark.django_db
def test_index_excludes_another_sites_articles(client, mock_site_context):
    # Arrange
    other_site = SiteFactory()
    ArticleFactory(title="Elsewhere piece", site=other_site)
    ArticleFactory(title="Local piece")

    # Act
    response = client.get(reverse("blog:index"))

    # Assert
    body = response.content.decode()
    assert "Local piece" in body
    assert "Elsewhere piece" not in body


@pytest.mark.django_db
def test_index_shows_an_empty_state_when_there_are_no_articles(
    client, mock_site_context
):
    # Act
    response = client.get(reverse("blog:index"))

    # Assert
    assert response.status_code == 200
    body = response.content.decode()
    assert "Articles" in body
    assert "content_save" in body


@pytest.mark.django_db
def test_index_byline_obeys_show_date(client, mock_site_context):
    # Arrange
    ArticleFactory(title="Dated", published_on=date(2026, 3, 9), show_date=True)
    ArticleFactory(title="Undated", published_on=date(2026, 4, 9), show_date=False)

    # Act
    response = client.get(reverse("blog:index"))

    # Assert
    body = response.content.decode()
    assert '<time datetime="2026-03-09">' in body
    assert '<time datetime="2026-04-09">' not in body


@pytest.mark.django_db
def test_article_body_is_wrapped_in_the_markdown_container(client, mock_site_context):
    # Arrange
    article = ArticleFactory(content="First paragraph.\n\nSecond paragraph.")

    # Act
    response = client.get(reverse("blog:article_detail", kwargs={"slug": article.slug}))

    # Assert
    body = response.content.decode()
    assert re.search(
        r'<div class="[^"]*space-y-4[^"]*">\s*<p>First paragraph\.</p>', body
    )


@pytest.fixture
def footer_with_image(
    settings: pytest_django.fixtures.SettingsWrapper, tmp_path: Path
) -> None:
    """Override the footer partial with one that renders an image.

    A downstream project puts its footer logo here, so the article-page tests
    must hold up with an <img> after </main>.
    """
    partial = tmp_path / "partials" / "footer_bar.html"
    partial.parent.mkdir()
    partial.write_text('<footer><img src="/static/logo.png" alt=""></footer>')
    templates = copy.deepcopy(settings.TEMPLATES)
    templates[0]["DIRS"] = [str(tmp_path), *templates[0]["DIRS"]]
    settings.TEMPLATES = templates


@pytest.mark.django_db
@pytest.mark.usefixtures("footer_with_image")
def test_article_page_orders_back_link_title_subtitle_byline_then_body(
    client, mock_site_context
):
    # Arrange
    article = ArticleFactory(
        title="Ordered Title",
        subtitle="Ordered subtitle",
        author="Ada Lovelace",
        published_on=date(2026, 3, 9),
        content="Body paragraph.",
    )

    # Act
    body = _get_article_page(client, article)

    # Assert
    main = _main_region(body)
    positions = [
        main.index(f'href="{reverse("blog:index")}"'),
        main.index("Ordered Title</h1>"),
        main.index("Ordered subtitle"),
        main.index("Ada Lovelace"),
        main.index("<p>Body paragraph.</p>"),
    ]
    assert positions == sorted(positions)


@pytest.mark.django_db
def test_byline_puts_the_author_before_the_date(client, mock_site_context):
    # Arrange
    article = ArticleFactory(author="Ada Lovelace", published_on=date(2026, 3, 9))

    # Act
    body = _get_article_page(client, article)

    # Assert
    assert body.index("Ada Lovelace") < body.index('<time datetime="2026-03-09">')


@pytest.mark.django_db
def test_index_heading_and_back_link_use_the_default_blog_name(
    client, mock_site_context
):
    # Arrange
    article = ArticleFactory()

    # Act
    index = client.get(reverse("blog:index")).content.decode()
    detail = _get_article_page(client, article)

    # Assert
    assert re.search(r"<h1>\s*Articles\s*</h1>", index)
    assert re.search(
        rf'<a href="{reverse("blog:index")}"[^>]*>.*?Articles\s*</a>', detail, re.DOTALL
    )


@pytest.mark.django_db
@override_settings(BLOG_NAME="Posts")
def test_index_heading_title_and_back_link_use_the_configured_blog_name(
    client, mock_site_context
):
    # Arrange
    article = ArticleFactory()

    # Act
    index = client.get(reverse("blog:index")).content.decode()
    detail = _get_article_page(client, article)

    # Assert
    assert re.search(r"<h1>\s*Posts\s*</h1>", index)
    assert _title(index).startswith("Posts")
    assert re.search(
        rf'<a href="{reverse("blog:index")}"[^>]*>.*?Posts\s*</a>', detail, re.DOTALL
    )


@pytest.mark.django_db
def test_article_with_an_image_emits_an_absolute_og_image_and_large_twitter_card(
    client, article_with_image
):
    # Act
    body = _get_article_page(client, article_with_image)

    # Assert
    og_image = _meta(body, "property", "og:image")
    assert og_image
    assert og_image.startswith("http://testserver/")
    assert og_image.endswith(article_with_image.image_file.file.url)
    assert _meta(body, "property", "og:image:alt") == "A grey square"
    assert _meta(body, "name", "twitter:card") == "summary_large_image"


@pytest.mark.django_db
def test_decorative_image_emits_og_image_without_alt(client, article_with_image):
    # Arrange
    article_with_image.image_alt = ""
    article_with_image.save()

    # Act
    body = _get_article_page(client, article_with_image)

    # Assert
    assert _meta(body, "property", "og:image")
    assert _meta(body, "property", "og:image:alt") is None


@pytest.mark.django_db
@pytest.mark.usefixtures("footer_with_image")
def test_header_image_sits_between_the_byline_and_the_body(client, article_with_image):
    # Arrange
    article_with_image.author = "Ada Lovelace"
    article_with_image.content = "Body paragraph."
    article_with_image.save()

    # Act
    body = _get_article_page(client, article_with_image)

    # Assert
    main = _main_region(body)
    assert main.count("<img") == 1
    [image_tag] = re.findall(r"<img[^>]*>", main)
    assert f'src="{article_with_image.image_file.file.url}"' in image_tag
    assert 'alt="A grey square"' in image_tag
    assert main.index("Ada Lovelace") < main.index("<img")
    assert main.index("<img") < main.index("Body paragraph.")


@pytest.mark.django_db
@pytest.mark.usefixtures("footer_with_image")
def test_article_without_an_image_has_no_img_before_the_body(client, mock_site_context):
    # Arrange
    article = ArticleFactory(content="Body paragraph.")

    # Act
    body = _get_article_page(client, article)

    # Assert
    main = _main_region(body)
    assert "<img" not in main[: main.index("Body paragraph.")]


@pytest.mark.django_db
@pytest.mark.usefixtures("footer_with_image")
def test_decorative_header_image_renders_empty_alt(client, article_with_image):
    # Arrange
    article_with_image.image_alt = ""
    article_with_image.save()

    # Act
    body = _get_article_page(client, article_with_image)

    # Assert
    main = _main_region(body)
    [image_tag] = re.findall(r"<img[^>]*>", main)
    assert 'alt=""' in image_tag


@pytest.mark.django_db
@pytest.mark.usefixtures("footer_with_image")
def test_article_page_main_region_excludes_an_image_in_the_footer(
    client: Client, article_with_image: Article
) -> None:
    # Act
    body = _get_article_page(client, article_with_image)

    # Assert
    assert "/static/logo.png" in body
    assert "/static/logo.png" not in _main_region(body)


@pytest.mark.django_db
def test_index_renders_each_title_as_a_link_inside_a_card(client, mock_site_context):
    article = ArticleFactory(title="Card piece")

    body = client.get(reverse("blog:index")).content.decode()

    assert re.search(
        rf'<article[^>]*>.*?<a href="{article.get_absolute_url()}"[^>]*>\s*Card piece\s*</a>.*?</article>',
        body,
        re.DOTALL,
    )


@pytest.mark.django_db
def test_index_shows_the_image_only_on_the_article_that_has_one(
    client, article_with_image
):
    ArticleFactory(title="Plain piece", file_path="articles/plain.md", slug="plain")

    body = client.get(reverse("blog:index")).content.decode()

    assert body.count('loading="lazy"') == 1
    assert article_with_image.image_file.file.url in body
    assert 'alt="A grey square"' in body


@pytest.mark.django_db
def test_index_query_count_does_not_grow_with_the_number_of_articles(
    client, article_with_image, django_assert_max_num_queries
):
    url = reverse("blog:index")
    client.get(url)  # warm caches that are not per-article
    with CaptureQueriesContext(connection) as one:
        client.get(url)

    for number in range(4):
        ArticleFactory(
            file_path=f"articles/extra-{number}.md",
            slug=f"extra-{number}",
            image="photo.png",
        )

    with django_assert_max_num_queries(len(one)):
        client.get(url)


@pytest.mark.django_db
def test_sitemap_lists_blog_index_and_published_articles(mock_site_context):
    # Arrange
    article = ArticleFactory(slug="why-we-teach")

    # Act
    body = Client().get(reverse("sitemap")).content.decode()

    # Assert
    assert f"{reverse('blog:index')}</loc>" in body
    assert f"{article.get_absolute_url()}</loc>" in body


@pytest.mark.django_db
def test_sitemap_leaves_out_hidden_and_other_site_articles(mock_site_context):
    # Arrange
    visible = ArticleFactory(slug="open-one")
    hidden = ArticleFactory(slug="secret-one", visibility=ArticleVisibility.HIDDEN)
    foreign = ArticleFactory(slug="elsewhere-one", site=SiteFactory())

    # Act
    body = Client().get(reverse("sitemap")).content.decode()

    # Assert
    assert f"{visible.get_absolute_url()}</loc>" in body
    assert f"{hidden.get_absolute_url()}</loc>" not in body
    assert f"{foreign.get_absolute_url()}</loc>" not in body


@pytest.mark.django_db
def test_robots_txt_allows_blog_index_alongside_courses(mock_site_context):
    # Act
    content = Client().get("/robots.txt").content.decode()

    # Assert
    assert f"Allow: {reverse('blog:index')}" in content
    assert "Allow: /courses/" in content


# In a concrete project `config` is the project's own package, so this would
# load the project's URLconf instead of FLS's.
@pytest.mark.fls_internal
@pytest.mark.django_db
def test_changed_prefix_moves_index_sitemap_and_robots_together(
    mock_site_context, blog_url_prefix
):
    # Arrange
    blog_url_prefix("news")
    article = ArticleFactory(slug="moved-one")

    # Act
    body = Client().get(reverse("sitemap")).content.decode()
    robots = Client().get("/robots.txt").content.decode()

    # Assert
    assert reverse("blog:index").startswith("/news/")
    assert "/news/moved-one/</loc>" in body
    assert article.get_absolute_url().startswith("/news/")
    assert "Allow: /news/" in robots


@pytest.mark.django_db
def test_index_omits_a_retired_published_article(
    client: Client, mock_site_context: object
) -> None:
    # Arrange
    ArticleFactory(title="Still here")
    gone: Article = ArticleFactory(title="Gone from source")
    retire(gone)

    # Act
    response = client.get(reverse("blog:index"))

    # Assert
    body = response.content.decode()
    assert "Still here" in body
    assert "Gone from source" not in body


@pytest.mark.django_db
def test_detail_of_a_retired_published_article_is_not_found(
    client: Client, mock_site_context: object
) -> None:
    # Arrange
    article: Article = ArticleFactory()
    retire(article)

    # Act
    response = client.get(reverse("blog:article_detail", kwargs={"slug": article.slug}))

    # Assert
    assert response.status_code == 404
