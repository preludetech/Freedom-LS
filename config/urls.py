"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

import os

from django.apps import apps
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path

from config.sitemaps import (
    ArticleSitemap,
    BlogIndexSitemap,
    CourseSitemap,
    StaticViewSitemap,
)
from config.views import robots_txt
from freedom_ls.blog.config import config as blog_config

ADMIN_URL = os.environ.get("DJANGO_ADMIN_URL", "admin/")


_sitemaps = {
    "static": StaticViewSitemap,
    "courses": CourseSitemap,
}
if apps.is_installed("freedom_ls.blog"):
    _sitemaps["blog_index"] = BlogIndexSitemap
    _sitemaps["articles"] = ArticleSitemap

# Spliced in ahead of the learner_interface catch-all so an article slug is
# never shadowed by it.
_blog_urlpatterns = (
    [path(f"{blog_config.BLOG_URL_PREFIX}/", include("freedom_ls.blog.urls"))]
    if apps.is_installed("freedom_ls.blog")
    else []
)

urlpatterns = [
    path("health/", include("freedom_ls.health.urls")),
    path(ADMIN_URL, admin.site.urls),
    # Robots and sitemap — registered before the learner_interface catch-all
    path("robots.txt", robots_txt, name="robots_txt"),
    path(
        "sitemap.xml",
        sitemap,
        {"sitemaps": _sitemaps},
        name="sitemap",
    ),
    path("", include("freedom_ls.referral_tracking.urls")),
    # path("content_preview/", include("content_engine.preview_urls")),
    path("educator/", include("freedom_ls.educator_interface.urls")),
    path("", include("freedom_ls.deployment.urls")),
    # Before allauth.urls: it redirects allauth's email and password pages.
    path("accounts/", include("freedom_ls.accounts.urls")),
    path("accounts/", include("allauth.urls")),
    *_blog_urlpatterns,
    *(
        [path("api/v1/", include("freedom_ls.api.urls"))]
        if apps.is_installed("freedom_ls.api")
        else []
    ),
    path("content/", include("freedom_ls.content_engine.urls")),
    path("", include("freedom_ls.public_profiles.urls")),
    path("", include("freedom_ls.learner_interface.urls")),
    path("notifications/", include("freedom_ls.comms.urls")),
    path("messages/", include("freedom_ls.comms.messaging_urls")),
    path("applications/", include("freedom_ls.course_applications.urls")),
    path("forms/", include("freedom_ls.form_engine.urls")),
    path("interest/", include("freedom_ls.course_interest.urls")),
    # path("_allauth/", include("allauth.headless.urls")),
]

# Serve media files during development
if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += [
        path("__reload__/", include("django_browser_reload.urls")),
        # QA-TEMP: toast playground (removed once toast spec QA is complete)
        path("qa/", include("freedom_ls.qa_helpers.urls")),
        path("panel-framework/", include("panel_framework.urls")),
    ]

    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    urlpatterns += debug_toolbar_urls()

handler403 = "freedom_ls.base.views.permission_denied"
