"""A URLconf with one page, for the page link tests."""

from django.http import HttpRequest, HttpResponse
from django.urls import path


def thing_page(request: HttpRequest, thing: str) -> HttpResponse:
    return HttpResponse(thing)


urlpatterns = [path("things/<str:thing>/", thing_page, name="page_link_thing")]
