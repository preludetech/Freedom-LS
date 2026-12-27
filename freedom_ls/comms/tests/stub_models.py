"""A site-aware stand-in for the thing a notification is about: it has a title
to put in the message and a slug to link by."""

from __future__ import annotations

import factory

from django.db import models

from freedom_ls.site_aware_models.factories import SiteAwareFactory
from freedom_ls.site_aware_models.models import SiteAwareModel


class StubCourse(SiteAwareModel):
    title = models.CharField(max_length=120)
    slug = models.SlugField(max_length=50)

    class Meta:
        app_label = "freedom_ls_comms"


class StubCourseFactory(SiteAwareFactory):
    class Meta:
        model = StubCourse

    title = "Stub Course"
    slug = factory.Sequence(lambda n: f"stub-course-{n}")
