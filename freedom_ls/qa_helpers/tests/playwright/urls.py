"""The project URLconf plus the QA helper pages.

The project mounts those pages only when DEBUG is on as the URLconf is imported,
and tests run with DEBUG off.
"""

from django.urls import include, path

urlpatterns = [
    path("qa/", include("freedom_ls.qa_helpers.urls")),
    path("", include("config.urls")),
]
