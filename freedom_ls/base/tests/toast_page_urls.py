"""A URLconf with one page built on `_base.html`, for the toast browser tests."""

from django.http import HttpRequest, HttpResponse
from django.template import RequestContext, Template
from django.urls import path

# The header and footer are empty: they link to pages this URLconf does not serve.
_PAGE = """{% extends "_base.html" %}
{% block header %}{% endblock header %}
{% block content %}{% endblock content %}
{% block footer %}{% endblock footer %}
"""


def toast_page(request: HttpRequest) -> HttpResponse:
    return HttpResponse(Template(_PAGE).render(RequestContext(request)))


urlpatterns = [path("toast-page/", toast_page, name="toast_page")]
