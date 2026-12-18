import contextlib
from collections.abc import Iterator

from guardian.admin import GuardedModelAdmin
from import_export.admin import ExportActionMixin
from import_export.formats.base_formats import Format
from unfold.admin import ModelAdmin, TabularInline
from unfold.contrib.import_export.forms import ExportForm

from django.contrib import admin
from django.contrib.admin import ListFilter
from django.contrib.admin.exceptions import NotRegistered
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.admin.views.main import SEARCH_VAR, ChangeList
from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db.models import Model, QuerySet
from django.http import Http404, HttpRequest, HttpResponse
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import SafeString

from freedom_ls.audit_log.admin_hooks import VIA_DJANGO_ADMIN, AuditedAdminMixin
from freedom_ls.audit_log.types import JSONValue
from freedom_ls.audit_log.writer import acting_user, record_entry
from freedom_ls.site_aware_models.admin_exports import FormulaSafeCSV
from freedom_ls.site_aware_models.forms import ConstraintValidationFormMixin
from freedom_ls.site_aware_models.models import SiteTimeZoneConfig, get_cached_site

with contextlib.suppress(NotRegistered):
    admin.site.unregister(Site)


class SiteAwareModelAdmin(AuditedAdminMixin, ModelAdmin):
    """Base admin class for site-aware models"""

    exclude = ["site"]

    class Media:
        css = {"all": ["site_aware_models/css/admin.css"]}


class ReadOnlyAdminMixin:
    """No add, change or delete for anyone, superusers included: the rows are written by
    the app, never by hand. Delete being denied also drops the delete_selected action."""

    def has_add_permission(
        self, request: HttpRequest, obj: Model | None = None
    ) -> bool:
        return False

    def has_change_permission(
        self, request: HttpRequest, obj: Model | None = None
    ) -> bool:
        return False

    def has_delete_permission(
        self, request: HttpRequest, obj: Model | None = None
    ) -> bool:
        return False


class SiteAwareExportModelAdmin(ExportActionMixin, SiteAwareModelAdmin):
    """Site-aware admin with a CSV export action and an "Export" changelist button.

    Both download immediately: only one format is offered, so the package's
    intermediate form has nothing to ask. The format is fixed in code rather
    than through ``IMPORT_EXPORT_FORMATS`` so a downstream settings file
    cannot swap in one without formula escaping. Subclasses declare
    ``resource_classes`` with a ``SiteAwareModelResource``.

    The package's default export permission is "any staff user", which would
    let staff with no permission on the model download every row through the
    export URL. Export is gated on view permission instead.

    The detail-page export button is off: it posts to the change view, which
    denies any user without change permission.

    Each export writes one ``record.exported`` audit entry on the request's
    site, whichever of the button or the action started it. The entry keeps
    the filter values the changelist's declared filters accept and whether a
    search was used, never the search text.
    """

    export_form_class = ExportForm
    skip_export_form = True
    skip_export_form_from_action = True
    show_change_form_export = False

    def get_export_formats(self) -> list[type[FormulaSafeCSV]]:
        return [FormulaSafeCSV]

    def has_export_permission(self, request: HttpRequest) -> bool:
        allowed: bool = self.has_view_permission(request)
        return allowed

    def _do_file_export(
        self,
        file_format: Format,
        request: HttpRequest,
        queryset: QuerySet[Model],
        **kwargs: object,
    ) -> HttpResponse:
        response: HttpResponse = super()._do_file_export(
            file_format, request, queryset, **kwargs
        )
        site = get_cached_site(request)
        if not isinstance(site, Site):
            raise TypeError("an admin export needs a stored Site to record against")
        # The export action posts back to the changelist URL, whose query
        # string still holds the filters and search. They describe the export
        # only when it covers every matching row, not rows picked by hand.
        picked = (
            ACTION_CHECKBOX_NAME in request.POST
            and request.POST.get("select_across") != "1"
        )
        record_entry(
            action="record.exported",
            actor=acting_user(request),
            target=site,
            target_label=site.name,
            organisation=None,
            details={
                "via": VIA_DJANGO_ADMIN,
                "model": str(self.model._meta.verbose_name),
                "count": queryset.count(),
                "filters": {} if picked else self._declared_filter_values(request),
                "filter_labels": [] if picked else self._active_filter_labels(request),
                "search": not picked and bool(request.GET.get(SEARCH_VAR)),
            },
        )
        return response

    def _declared_filter_values(self, request: HttpRequest) -> dict[str, JSONValue]:
        """The query-string values the changelist's declared filters read, so a
        hand-typed lookup never reaches an entry."""
        return {
            name: value
            for _, _, values in self._active_filters(request)
            for name, value in values.items()
        }

    def _active_filter_labels(self, request: HttpRequest) -> list[JSONValue]:
        """Each filter the request narrowed by, as the sidebar words it: the
        filter's title and the selected choice's text."""
        labels: list[JSONValue] = []
        for filter_spec, selected, values in self._active_filters(request):
            title = str(filter_spec.title)
            labels.append(
                {
                    "label": title[:1].upper() + title[1:],
                    "value": ", ".join(values.values())
                    if selected is None
                    else selected,
                }
            )
        return labels

    def _active_filters(
        self, request: HttpRequest
    ) -> Iterator[tuple[ListFilter, str | None, dict[str, str]]]:
        """Each declared filter the request narrowed by, with its selected
        choice's text and its parameters. A filter form submits the boxes left
        empty too, so a blank value counts only where it is itself a choice."""
        changelist = self.get_changelist_instance(request)
        for filter_spec in changelist.filter_specs:
            sent = {
                name: request.GET[name]
                for name in filter_spec.expected_parameters()
                if name in request.GET
            }
            if not sent:
                continue
            selected = self._selected_choice_text(filter_spec, changelist)
            values = {
                name: value
                for name, value in sent.items()
                if value or selected is not None
            }
            if values:
                yield filter_spec, selected, values

    @staticmethod
    def _selected_choice_text(
        filter_spec: ListFilter, changelist: ChangeList
    ) -> str | None:
        """The text of the choice the filter has selected, or None when it
        cannot say. Some filters (a dropdown over a related model) yield a form
        and no ``selected`` flag, so those fall back to the related object's
        text, matched on the value in the filter's own parameter."""
        for choice in filter_spec.choices(changelist):
            if choice.get("selected"):
                return str(choice["display"])
        lookup_kwarg = getattr(filter_spec, "lookup_kwarg", None)
        lookup_choices = getattr(filter_spec, "lookup_choices", None)
        value: object = (
            filter_spec.used_parameters.get(lookup_kwarg) if lookup_kwarg else None
        )
        # Django's field filters keep each parameter as the list of its values.
        if isinstance(value, list):
            value = value[-1] if value else None
        if value is None or lookup_choices is None:
            return None
        for pk_value, text in lookup_choices:
            if str(pk_value) == str(value):
                return str(text)
        return None


class GuardedSiteAwareModelAdmin(AuditedAdminMixin, ModelAdmin, GuardedModelAdmin):
    """Site-aware admin with guardian's object-permission UI.

    Unfold's ModelAdmin first, guardian second, per the combination documented
    in the admin-guardian resource. That resource also warns the pairing is not
    guaranteed by either package, so the object-permissions page is checked by
    hand before anything relies on it.
    """

    exclude = ["site"]
    Media = SiteAwareModelAdmin.Media


class SiteTimeZoneConfigAdminForm(ConstraintValidationFormMixin):
    """Checks the one-row-per-site constraint while cleaning, not at the database."""

    class Meta:
        model = SiteTimeZoneConfig
        fields = ["time_zone", "show_time_zone_to_learners"]


@admin.register(SiteTimeZoneConfig)
class SiteTimeZoneConfigAdmin(SiteAwareModelAdmin):
    audit_value_fields = ("time_zone", "show_time_zone_to_learners")
    form = SiteTimeZoneConfigAdminForm
    list_display = ["time_zone", "show_time_zone_to_learners"]
    fields = ["time_zone", "show_time_zone_to_learners"]


def admin_page_context(
    request: HttpRequest, model_admin: ModelAdmin, title: str
) -> dict[str, object]:
    """Context a custom admin page needs to render inside the admin shell.

    `each_context` is what supplies the sidebar, theme colours and branding;
    `model_admin` is what the admin header turns into a breadcrumb trail back
    to the model's changelist. A hand-rolled context dict loses both.
    """
    return {
        **model_admin.admin_site.each_context(request),
        "model_admin": model_admin,
        "title": title,
    }


def ids_from(request: HttpRequest, model: type[Model]) -> list[object]:
    """The primary keys named by `ids`, a comma-separated list in POST or GET.

    A part that is not a valid key for the model is a 404, so a hand-typed
    URL never reaches the database with a malformed value.
    """
    source = request.POST if request.method == "POST" else request.GET
    pk_field = model._meta.pk
    try:
        return [
            pk_field.to_python(part)
            for part in source.get("ids", "").split(",")
            if part
        ]
    except ValidationError as exc:
        raise Http404 from exc


def admin_change_link(
    request: HttpRequest, obj: Model, label: str | None = None
) -> SafeString:
    """A link to obj's admin change page, or its text when this reader could not open it.

    Asks the registered ModelAdmin rather than a permission string, so an admin
    with its own view rule answers for itself. A link that ends in a 403 is
    worse than none.
    """
    text = label if label is not None else str(obj)
    try:
        can_view = admin.site.get_model_admin(type(obj)).has_view_permission(
            request, obj
        )
    except NotRegistered:
        can_view = False
    if not can_view:
        return format_html("{}", text)
    opts = obj._meta
    url = reverse(f"admin:{opts.app_label}_{opts.model_name}_change", args=[obj.pk])
    return format_html(
        '<a href="{}" class="text-primary-600 dark:text-primary-500">{}</a>',
        url,
        text,
    )


class ReadOnlyInline(ReadOnlyAdminMixin, TabularInline):
    """A record's rows that only a service writes, so the inline offers no add, change or
    delete."""

    exclude = ["site"]
    extra = 0
