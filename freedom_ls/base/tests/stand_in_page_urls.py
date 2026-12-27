"""The project's URLconf with a stand-in page for every page link name."""

from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse
from django.urls import URLResolver, path, re_path
from django.urls.resolvers import RoutePattern


def stand_in_page(request: HttpRequest, **kwargs: str) -> HttpResponse:
    return HttpResponse("stand-in page")


STAND_IN_PAGE_LINKS: dict[str, str] = {
    name: f"stand_in_{name}"
    for name in (
        "dashboard",
        "courses",
        "course_detail",
        "course_home",
        "initiate_course_access",
        "express_interest",
        "educator_page",
        "article_detail",
    )
}

urlpatterns = [
    path("stand-in/dashboard/", stand_in_page, name="stand_in_dashboard"),
    path("stand-in/courses/", stand_in_page, name="stand_in_courses"),
    path(
        "stand-in/courses/<slug:course_slug>/detail/",
        stand_in_page,
        name="stand_in_course_detail",
    ),
    path(
        "stand-in/courses/<slug:course_slug>/",
        stand_in_page,
        name="stand_in_course_home",
    ),
    path(
        "stand-in/courses/<slug:course_slug>/access/",
        stand_in_page,
        name="stand_in_initiate_course_access",
    ),
    path(
        "stand-in/courses/<slug:course_slug>/express-interest/",
        stand_in_page,
        name="stand_in_express_interest",
    ),
    re_path(
        r"^stand-in/organisations/(?P<organisation_slug>[-\w]+)/(?P<path_string>.*)$",
        stand_in_page,
        name="stand_in_educator_page",
    ),
    path(
        "stand-in/articles/<slug:slug>/",
        stand_in_page,
        name="stand_in_article_detail",
    ),
    # Not `include()`, which imports the module at once: this one is imported while
    # tests are collected, before DEBUG is forced off, and a project's URLconf may
    # mount development-only routes under DEBUG.
    URLResolver(RoutePattern("", is_endpoint=False), settings.ROOT_URLCONF),
]
