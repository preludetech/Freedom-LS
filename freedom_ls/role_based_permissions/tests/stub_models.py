"""A site-aware stub model to grant object roles on, so role assignment is
tested without borrowing a model from an app that depends on
`role_based_permissions`."""

from __future__ import annotations

import factory

from django.db import models

from freedom_ls.organisations.factories import OrganisationFactory
from freedom_ls.organisations.models import Organisation
from freedom_ls.site_aware_models.factories import SiteAwareFactory
from freedom_ls.site_aware_models.models import SiteAwareModel

VIEW_STUB = "freedom_ls_role_based_permissions.view_stubtarget"
CHANGE_STUB = "freedom_ls_role_based_permissions.change_stubtarget"
ADD_STUB = "freedom_ls_role_based_permissions.add_stubtarget"


class StubTarget(SiteAwareModel):
    name = models.CharField(max_length=120)
    # DO_NOTHING and no constraint: deleting an organisation elsewhere in the
    # suite must not query this table, which exists only in these tests.
    organisation = models.ForeignKey(
        Organisation,
        null=True,
        blank=True,
        on_delete=models.DO_NOTHING,
        db_constraint=False,
        related_name="+",
    )

    class Meta:
        app_label = "freedom_ls_role_based_permissions"

    def __str__(self) -> str:
        return self.name


class StubTargetFactory(SiteAwareFactory):
    class Meta:
        model = StubTarget

    name = factory.Sequence(lambda n: f"Stub target {n}")
    organisation = factory.SubFactory(OrganisationFactory)
