"""The actions of the public profile section, each saving part of the signed-in
user's own profile."""

import copy
from typing import cast

from panel_framework.actions import (
    INLINE_FORM_TEMPLATE,
    REFRESH_SUBMIT_NAME,
    EditAction,
    FormPanelAction,
    PostOnClickAction,
    changed_response,
    refusal_response,
)
from panel_framework.context import PanelContext
from panel_framework.events import build_hx_trigger

from django import forms
from django.contrib import messages
from django.http import HttpRequest, HttpResponse, QueryDict
from django.urls import reverse

from freedom_ls.base.analytics_events import visitor_country
from freedom_ls.base.browser_country import browser_country
from freedom_ls.public_profiles import site_config
from freedom_ls.public_profiles.cities import region_names
from freedom_ls.public_profiles.countries import country_codes
from freedom_ls.public_profiles.forms import (
    AboutForm,
    HandleForm,
    LinksForm,
    PlaceForm,
    SwitchOnForm,
    handle_unavailable_error,
)
from freedom_ls.public_profiles.handles import suggest_handle
from freedom_ls.public_profiles.models import City, PublicProfile
from freedom_ls.public_profiles.publishing import (
    HandleTakenError,
    change_handle,
    consent_text,
    switch_off,
    switch_on,
)

ABOUT_CHANGED = "publicProfileAboutChanged"
LINKS_CHANGED = "publicProfileLinksChanged"
OTHER_LINKS_CHANGED = "publicProfileOtherLinksChanged"
PLACE_CHANGED = "publicProfilePlaceChanged"
WORK_EXPERIENCE_CHANGED = "publicProfileWorkExperienceChanged"
PUBLICATION_CHANGED = "publicProfilePublicationChanged"

# A name the section config grants on the user's own row. It is not a Django
# permission: a learner holds none of those on their own profile.
CHANGE_OWN_PUBLIC_PROFILE = "change_own_public_profile"


class _InlineEditAction(EditAction):
    """A form on the page that saves some of the profile's fields."""

    # Named explicitly: EditAction falls back to the model's change permission.
    capability = CHANGE_OWN_PUBLIC_PROFILE
    renders_in_footer = False
    autofocus_first_field = False
    template_name = INLINE_FORM_TEMPLATE


class EditAboutAction(_InlineEditAction):
    label = "Edit about"
    action_name = "edit_about"
    inline_form_id = "public-profile-about-form"
    success_message = "About saved."

    def __init__(self, profile: PublicProfile) -> None:
        super().__init__(
            form_class=AboutForm,
            form_title="About",
            instance=profile,
            success_events=(ABOUT_CHANGED,),
        )


class EditLinksAction(_InlineEditAction):
    label = "Edit links"
    action_name = "edit_links"
    inline_form_id = "public-profile-links-form"
    success_message = "Links saved."

    def __init__(self, profile: PublicProfile) -> None:
        super().__init__(
            form_class=LinksForm,
            form_title="Links",
            instance=profile,
            success_events=(LINKS_CHANGED,),
        )


def _guessed_country(request: HttpRequest) -> str:
    """Where the visitor seems to be, when that is a country on offer: the
    proxy's answer first, then the browser's languages."""
    countries = country_codes()
    from_proxy = visitor_country(request)
    if from_proxy in countries:
        return from_proxy
    accept_language = request.headers.get("Accept-Language", "")
    return browser_country(accept_language, countries) or ""


def _without_stale_place[Query: QueryDict](query: Query) -> Query:
    """The query without a province its country does not have, and without a city
    that is outside the country or the province kept."""
    country = query.get("country", "")
    region = query.get("region", "")
    stale = []
    if region and region not in region_names(country):
        stale.append("region")
        region = ""
    city = query.get("city", "")
    if city:
        cities = City.objects.filter(country_code=country)
        if region:
            cities = cities.filter(region=region)
        if not (city.isdecimal() and cities.filter(pk=city).exists()):
            stale.append("city")
    if not stale:
        return query
    # A mutable copy, typed as what it stands in for.
    kept = copy.copy(query)
    for name in stale:
        del kept[name]
    return kept


class EditPlaceAction(EditAction):
    """The Place dialog. It suggests a country to a profile that has none, and
    nothing is stored until the learner saves."""

    action_name = "edit_place"
    capability = CHANGE_OWN_PUBLIC_PROFILE
    refresh_on_change = ("country", "region")
    # Choosing a city needs JavaScript, so the province needs no button.
    refresh_labels = {"country": "Show this country's provinces", "region": ""}
    after_fields_template = "public_profiles/partials/city_credit.html"

    def __init__(self, profile: PublicProfile) -> None:
        super().__init__(
            form_class=PlaceForm,
            form_title="Edit place",
            instance=profile,
            success_events=(PLACE_CHANGED,),
        )

    def get_form_kwargs(self, ctx: PanelContext) -> dict[str, object]:
        kwargs = super().get_form_kwargs(ctx)
        if not _profile_of(ctx).country:
            kwargs["initial"] = {"country": _guessed_country(ctx.request)}
        return kwargs

    def get_form(self, ctx: PanelContext) -> forms.BaseForm:
        # A refresh binds the dialog to what was typed only while all of it is
        # valid, so a province or city left over from an earlier choice would
        # throw away every value. A save keeps both, and the form refuses them.
        request = ctx.request
        if request.method != "POST":
            request.GET = _without_stale_place(request.GET)
        elif REFRESH_SUBMIT_NAME in request.POST:
            request.POST = _without_stale_place(request.POST)
        return super().get_form(ctx)


def _profile_of(ctx: PanelContext) -> PublicProfile:
    return cast(PublicProfile, ctx.instance)


def _address(ctx: PanelContext) -> str:
    """The public page's address up to the handle, without the scheme."""
    path = reverse("public_profiles:profile", kwargs={"handle": "-"})
    return ctx.request.get_host() + path.removesuffix("-/")


def _consent_text(ctx: PanelContext) -> str:
    return consent_text(site_config.display_name(_profile_of(ctx).site))


class _HandleAction(FormPanelAction):
    """A dialog that takes a handle."""

    capability = CHANGE_OWN_PUBLIC_PROFILE

    def get_form_kwargs(self, ctx: PanelContext) -> dict[str, object]:
        profile = _profile_of(ctx)
        return {
            "data": ctx.request.POST if ctx.request.method == "POST" else None,
            "profile": profile,
            "address": _address(ctx),
            "initial": {"handle": suggest_handle(profile)},
        }

    def handle_taken_response(
        self, ctx: PanelContext, form: forms.BaseForm
    ) -> HttpResponse:
        """The dialog with the error a taken handle always gets, for a handle
        another learner took after the form checked it."""
        form.add_error("handle", handle_unavailable_error())
        return self.form_invalid(ctx, form)

    def refuse_stale_section(
        self, ctx: PanelContext, *, title: str, message: str
    ) -> HttpResponse:
        """A refusal of a control the section no longer offers. It refreshes the
        section too, so the page behind the dialog shows the real state."""
        response = refusal_response(ctx, title=title, message=message)
        response["HX-Trigger"] = build_hx_trigger(
            self.get_success_events(_profile_of(ctx))
        )
        return response


class SwitchOnAction(_HandleAction):
    label = "Switch on"
    variant = "primary"
    action_name = "switch_on"
    form_title = "Switch on"
    form_class = SwitchOnForm
    submit_buttons = [{"label": "Switch on", "variant": "primary"}]
    success_events = (PUBLICATION_CHANGED,)
    after_fields_template = "public_profiles/partials/consent_text.html"

    def is_offered(self, ctx: PanelContext) -> bool:
        profile = _profile_of(ctx)
        return not profile.is_on and bool(profile.public_name)

    def get_form_kwargs(self, ctx: PanelContext) -> dict[str, object]:
        return {**super().get_form_kwargs(ctx), "consent_text": _consent_text(ctx)}

    def get_after_fields_context(
        self, ctx: PanelContext, form: forms.BaseForm
    ) -> dict[str, object]:
        return {"consent_text": _consent_text(ctx)}

    def _refuse_without_name(self, ctx: PanelContext) -> HttpResponse | None:
        if _profile_of(ctx).public_name:
            return None
        return self.refuse_stale_section(
            ctx,
            title=self.form_title,
            message="Add your name in Personal details first.",
        )

    def _refuse_already_on(self, ctx: PanelContext) -> HttpResponse:
        return self.refuse_stale_section(
            ctx, title="Your page is already on", message="Nothing was changed."
        )

    def render_fragment(self, ctx: PanelContext) -> HttpResponse:
        return self._refuse_without_name(ctx) or super().render_fragment(ctx)

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        refusal = self._refuse_without_name(ctx)
        if refusal is not None:
            return refusal
        # Before validation: a stale tab is told the page is on, whatever it
        # typed.
        if _profile_of(ctx).is_on:
            return self._refuse_already_on(ctx)
        return super().handle_submit(ctx)

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        profile = _profile_of(ctx)
        try:
            # The text is this request's own, never one that was posted.
            switched = switch_on(
                profile, form.cleaned_data["handle"], _consent_text(ctx)
            )
        except HandleTakenError:
            return self.handle_taken_response(ctx, form)
        if not switched:
            return self._refuse_already_on(ctx)
        return changed_response(self.get_success_events(profile))


class ChangeLinkAction(_HandleAction):
    label = "Change link"
    action_name = "change_link"
    variant = "secondary"
    form_title = "Change link"
    form_class = HandleForm
    success_events = (PUBLICATION_CHANGED,)
    template_name = "public_profiles/modal/change_link.html"

    def is_offered(self, ctx: PanelContext) -> bool:
        return _profile_of(ctx).is_on

    def _refuse_off(self, ctx: PanelContext) -> HttpResponse:
        return self.refuse_stale_section(
            ctx, title="Your page is off", message="Nothing was changed."
        )

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        # Before validation: a stale tab is told the page is off, whatever it
        # typed.
        if not _profile_of(ctx).is_on:
            return self._refuse_off(ctx)
        return super().handle_submit(ctx)

    def form_valid(self, ctx: PanelContext, form: forms.BaseForm) -> HttpResponse:
        profile = _profile_of(ctx)
        try:
            changed = change_handle(profile, form.cleaned_data["handle"])
        except HandleTakenError:
            return self.handle_taken_response(ctx, form)
        if not changed:
            return self._refuse_off(ctx)
        return changed_response(self.get_success_events(profile))


class SwitchOffAction(PostOnClickAction):
    label = "Switch off"
    action_name = "switch_off"
    variant = "secondary"
    capability = CHANGE_OWN_PUBLIC_PROFILE
    renders_in_footer = True
    success_events = (PUBLICATION_CHANGED,)

    def is_offered(self, ctx: PanelContext) -> bool:
        return _profile_of(ctx).is_on

    def handle_submit(self, ctx: PanelContext) -> HttpResponse:
        profile = _profile_of(ctx)
        switch_off(profile)
        messages.success(ctx.request, "Your page is off. The link no longer works.")
        # htmx drops a 204's body, and the toast rides in the body. The 200
        # swaps nothing: the panel's refresh event shows the new state.
        response = HttpResponse(headers={"HX-Reswap": "none"})
        response["HX-Trigger"] = build_hx_trigger(self.get_success_events(profile))
        return response
