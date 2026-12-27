"""The Staff table of the educator interface."""

from __future__ import annotations

from collections.abc import Sequence
from typing import cast

from panel_framework.filters import TableFilter
from panel_framework.tables import (
    Column,
    DataTable,
    TableQuery,
)

from django.core.paginator import Page
from django.db.models import (
    CharField,
    OuterRef,
    Prefetch,
    QuerySet,
    StringAgg,
    Subquery,
    Value,
)
from django.db.models.functions import Cast
from django.http import (
    HttpRequest,
)

from freedom_ls.accounts.models import User
from freedom_ls.educator_interface.panels.common.request import (
    OrganisationScopedRequest,
)
from freedom_ls.educator_interface.panels.common.tables import (
    FULL_NAME_SEARCH_FIELD,
    annotate_full_name,
)
from freedom_ls.educator_interface.panels.staff.actions import holds_changeable_role
from freedom_ls.educator_interface.panels.staff.filters import (
    StaffRoleFilter,
    may_see_staff_roles,
)
from freedom_ls.educator_interface.staff import shown_cohort_roles, staff_role_entries
from freedom_ls.learner_management.models import (
    Cohort,
    Learner,
    StaffMember,
)
from freedom_ls.learner_management.queries import (
    COHORT_ROLES,
    site_level_admins,
    staff_assignments,
    staff_of,
)
from freedom_ls.organisations.models import Organisation

__all__ = [
    "StaffDataTable",
]

COHORT_NAMES_ANNOTATION = "cohort_names"


def _cohort_names(organisation: Organisation) -> Subquery:
    """The names of the organisation's cohorts a staff member holds a cohort
    role on, joined by line breaks so a search term never spans two names.
    The outer query is the user."""
    held_keys = staff_assignments(organisation).filter(
        user=OuterRef(OuterRef("pk")), role__in=COHORT_ROLES
    )
    return Subquery(
        Cohort.objects.filter(organisation=organisation)
        .annotate(key=Cast("pk", output_field=CharField()))
        .filter(key__in=held_keys.values("object_id"))
        .order_by()
        .values("organisation")
        .annotate(names=StringAgg("name", delimiter=Value("\n")))
        .values("names"),
        output_field=CharField(),
    )


class StaffDataTable(DataTable):
    noun = "staff members"
    noun_singular = "staff member"
    search_fields = [
        "first_name",
        "last_name",
        "email",
        FULL_NAME_SEARCH_FIELD,
        COHORT_NAMES_ANNOTATION,
    ]
    default_sort = "first_name"
    empty_message = "No staff yet. Add the first staff member to give someone access to this organisation."
    empty_no_results = "No staff members match these filters."
    # Four columns, one of them buttons, need more room than a tablet or the
    # space beside the quick view gives.
    cards_when_narrow = True
    card_template_name = "educator_interface/partials/staff_card.html"

    @classmethod
    def filter_queryset(
        cls,
        request: HttpRequest,
        queryset: QuerySet,
        query: TableQuery,
        filters: list[TableFilter] | None = None,
    ) -> QuerySet:
        """Search also matches the names of a person's cohorts, for a viewer who
        may see staff roles. Anyone else gets an empty value there, so a search
        never reveals who holds a role on a cohort."""
        organisation = cast(OrganisationScopedRequest, request).organisation
        cohort_names = (
            _cohort_names(organisation)
            if may_see_staff_roles(request)
            else Value("", output_field=CharField())
        )
        queryset = annotate_full_name(queryset).annotate(
            **{COHORT_NAMES_ANNOTATION: cohort_names}
        )
        return super().filter_queryset(request, queryset, query, filters)

    @staticmethod
    def get_queryset(request: HttpRequest) -> QuerySet:
        organisation = cast(OrganisationScopedRequest, request).organisation
        return staff_of(organisation).prefetch_related(
            Prefetch(
                "object_role_assignments",
                queryset=staff_assignments(organisation)
                .select_related("assigned_by")
                .prefetch_related("target"),
                to_attr="held_assignments",
            ),
            Prefetch(
                "staffmember_set",
                queryset=StaffMember.objects.filter(organisation=organisation),
                to_attr="member_rows",
            ),
            Prefetch(
                "learner_set",
                queryset=Learner.objects.filter(
                    organisation=organisation, is_active=True
                ),
                to_attr="learner_rows",
            ),
        )

    @staticmethod
    def get_filters() -> list[TableFilter]:
        return [StaffRoleFilter()]

    @classmethod
    def get_rows(
        cls,
        request: HttpRequest,
        queryset: QuerySet | Sequence[object],
        query: TableQuery,
    ) -> Page:
        page_obj = super().get_rows(request, queryset, query)
        site = cast(OrganisationScopedRequest, request).organisation.site
        site_level_ids = set(
            site_level_admins(site)
            .filter(pk__in=[row.pk for row in page_obj.object_list])
            .values_list("pk", flat=True)
        )
        for row in page_obj.object_list:
            row.is_site_level = row.pk in site_level_ids
            row.role_entries = staff_role_entries(row, site)
            row.organisation_roles = [
                entry for entry in row.role_entries if entry.target == "organisation"
            ]
            row.shown_cohort_roles = shown_cohort_roles(row, site)
            # A turned-off account can't be given a role, only lose one.
            row.may_edit_roles = row.is_active or holds_changeable_role(
                request, row.role_entries
            )
            row.is_inactive = not any(m.is_active for m in row.member_rows)
        return page_obj

    @staticmethod
    def get_columns() -> list[Column]:
        return [
            Column(
                header="Staff member",
                template_name="educator_interface/data-table-cells/staff_member.html",
                sortable=True,
                sort_field="first_name",
                card="primary",
            ),
            Column(
                header="Organisation roles",
                template_name="educator_interface/data-table-cells/staff_organisation_roles.html",
                card="secondary",
            ),
            Column(
                header="Cohort roles",
                template_name="educator_interface/data-table-cells/staff_cohort_roles.html",
                card="secondary",
            ),
            Column(
                header="Staff member actions",
                template_name="educator_interface/data-table-cells/staff_member_actions.html",
                card="secondary",
            ),
        ]

    @staticmethod
    def get_row_label(row: object) -> str:
        return cast(User, row).display_name
