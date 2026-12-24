"""Views for course_applications."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, cast
from urllib.parse import urlencode
from uuid import UUID

from allauth.account import app_settings as allauth_account_settings
from allauth.account.adapter import get_adapter
from allauth.core import ratelimit
from allauth.core.internal import ratelimit as allauth_ratelimit

from django.contrib import messages
from django.contrib.sites.models import Site
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import QuerySet, prefetch_related_objects
from django.http import Http404, HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.crypto import salted_hmac
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from freedom_ls.accounts.forms import tripped_honeypot
from freedom_ls.accounts.models import User
from freedom_ls.accounts.utils import (
    get_client_ip,
    get_client_ip_or_none,
    redirect_to_acquisition_auth,
    redirect_to_auth,
)
from freedom_ls.base.exceptions import ClientIPUnavailable
from freedom_ls.base.page_links import page_link
from freedom_ls.content_engine.models import Course
from freedom_ls.course_access import get_course_access_backend
from freedom_ls.course_access.analytics_events import record_application_submitted
from freedom_ls.course_access.overrides import is_coming_soon_for_display
from freedom_ls.course_access.visibility import raise_404_if_unavailable
from freedom_ls.course_applications import transitions
from freedom_ls.course_applications.anonymous_session import (
    anonymous_applicant_for_course,
    application_of,
    forget_anonymous_applicant,
    owned_applications,
    remember_anonymous_applicant,
)
from freedom_ls.course_applications.applicant_email import (
    email_rate_limit_key,
    normalise_email,
)
from freedom_ls.course_applications.backends import APPLICATION_GATED
from freedom_ls.course_applications.claims import (
    ClaimOwner,
    attach_claimed_application,
    claim_sets_a_password,
    read_claim_token,
    resolve_claim_owner,
    update_applicant_email,
)
from freedom_ls.course_applications.emails import send_application_claim_email
from freedom_ls.course_applications.exceptions import ApplicationStateError
from freedom_ls.course_applications.forms import (
    ApplicantDetailsForm,
    ApplicantEmailForm,
)
from freedom_ls.course_applications.models import (
    ACTIVE_STATES,
    CLOSED_STATES,
    AnonymousApplicant,
    CourseApplication,
)
from freedom_ls.course_applications.queries import (
    get_application_for_course,
    organisation_for_new_application,
)
from freedom_ls.course_applications.transitions import submit_application
from freedom_ls.form_engine.conditions import current_path, sitting_path
from freedom_ls.form_engine.models import (
    Form,
    FormProgress,
    answered_options,
    answered_questions,
)
from freedom_ls.form_engine.page_flow import (
    PageSubmission,
    off_path_landing,
    page_context,
    render_form_page,
    resolve_page,
    submit_page,
)
from freedom_ls.form_engine.paging import (
    answered_counts,
    first_page_number_with_unanswered_required,
    resume_page_number,
    unanswered_required_in_form,
    unanswered_required_message,
)
from freedom_ls.form_engine.served_paper import ensure_served_paper
from freedom_ls.form_engine.session_access import allow_anonymous_form_progress
from freedom_ls.referral_tracking.conversions import record_conversion
from freedom_ls.referral_tracking.models import ConversionKind
from freedom_ls.site_aware_models.models import get_cached_site


def _active_or_new_application(
    course: Course, user: User
) -> tuple[CourseApplication, bool]:
    """The user's active application to `course`, created if they have none.

    Two racing creates converge: the loser hits the unique constraint inside a
    savepoint and re-reads the winner's row.
    """
    active = CourseApplication.objects.filter(
        user=user, course=course, state__in=ACTIVE_STATES
    )
    existing = active.first()
    if existing is not None:
        return existing, False
    try:
        with transaction.atomic():
            return (
                CourseApplication.objects.create(
                    user=user,
                    course=course,
                    organisation=organisation_for_new_application(course),
                ),
                True,
            )
    except IntegrityError:
        return active.get(), False


def _application_form(course: Course) -> Form | None:
    """The form applicants fill in, or None when the course has none to offer.

    A retired form is no form: a new application is not given a sitting of it.
    """
    form = course.application_form
    if form is None or form.is_retired:
        return None
    return form


def _start_application(
    course: Course,
    *,
    user: User | None = None,
    anonymous_applicant: AnonymousApplicant | None = None,
) -> tuple[CourseApplication, bool]:
    """The applicant's application to this course, created if they have none,
    and whether this call created it.

    The applicant is a signed-in user or an anonymous applicant, never both.
    An account holds at most one active application per course.

    A course that names an application form gets a sitting of that form created
    alongside the application; the sitting is a draft, not a submission. A
    course with no form has nothing to fill in, so creating the application is
    the request itself and it is submitted at once.
    """
    with transaction.atomic():
        # Both creation paths are race-safe (savepoint + IntegrityError catch +
        # re-get), so concurrent requests that both pass the existing-application
        # check still converge on one row.
        app: CourseApplication
        if user is None:
            app, created = CourseApplication.objects.get_or_create(
                course=course,
                anonymous_applicant=anonymous_applicant,
                defaults={"organisation": organisation_for_new_application(course)},
            )
        else:
            app, created = _active_or_new_application(course, user)
        # Locked before the sitting check: without it two overlapping calls
        # both see no sitting, each creates one, and the loser's sitting is
        # left with no user and no application to reach it by.
        app = CourseApplication.objects.select_for_update().get(pk=app.pk)
        application_form = _application_form(course)
        if application_form is None:
            if app.state == CourseApplication.State.DRAFT:
                submit_application(app)
        elif app.form_progress is None and app.state == CourseApplication.State.DRAFT:
            app.form_progress = FormProgress.objects.create(
                user=user, form=application_form
            )
            app.save(update_fields=["form_progress"])
    return app, created


def apply(request: HttpRequest, course_slug: str) -> HttpResponse:
    """Apply entry view.

    A learner who already has an active application is sent to its status page.
    One whose applications are all closed (withdrawn or rejected) starts a new
    one, which records its own conversion.

    A course that names an application form has nothing to confirm here: the
    application is not sent until the check-your-answers page. So any request,
    GET included, starts the application and its draft sitting and lands on the
    first form page. The course detail CTA is a plain link, so GET is the only
    request that link can make; starting twice converges on the same row.

    A course that names no form keeps the confirmation page, because there
    creating the application is the submission itself:
    GET: show confirmation page ("Apply to <course>?").
    POST: get_or_create the application, then redirect to status page.

    An anonymous visitor is sent through the applicant details step first (see
    `applicant_details`); no account exists for them until they follow the
    claim link in the confirmation email.

    Creation and submission run through `_start_application` and
    `transitions.submit_application`.
    """
    course = get_object_or_404(Course, slug=course_slug)

    # Enforce course visibility: hidden courses 404 for unregistered users.
    raise_404_if_unavailable(request.user, course)

    if not request.user.is_authenticated:
        return _anonymous_apply(request, course)
    user = cast(User, request.user)

    # An applicant with an active application always reaches its record, even if
    # the course was later flipped to coming-soon — so this short-circuit
    # precedes the coming-soon redirect below. A closed application does not
    # count: applying again is a new application, which a coming-soon course
    # does not accept.
    existing_app = get_application_for_course(user=user, course=course)
    if existing_app is not None and existing_app.state in ACTIVE_STATES:
        return redirect("course_applications:status", pk=existing_app.pk)

    coming_soon = _coming_soon_redirect(course)
    if coming_soon is not None:
        return coming_soon

    if _application_form(course) is not None or request.method == "POST":
        app, created = _start_application(course, user=user)
        if created:
            record_conversion(
                user=user,
                kind=ConversionKind.COURSE_APPLICATION,
                target=app,
                occurred_at=app.created_at,
                target_label=course.title,
            )
        if app.form_progress is not None:
            return redirect(_resume_url(app, app.form_progress))
        record_application_submitted(request, course)
        return redirect("course_applications:status", pk=app.pk)

    return render(
        request,
        "course_applications/apply.html",
        {"course": course},
    )


def _status_applications(request: HttpRequest) -> QuerySet[CourseApplication]:
    """The request's own applications with everything the status page reads."""
    return owned_applications(request).select_related(
        "course", "form_progress", "anonymous_applicant"
    )


def _unverified_applicant_of(app: CourseApplication) -> AnonymousApplicant:
    """The applicant whose address is still unproven, or 404: a verified
    application has no claim email to send or address to change."""
    applicant = app.unverified_applicant
    if applicant is None:
        raise Http404
    return applicant


def _report_claim_email(request: HttpRequest, app: CourseApplication) -> None:
    """Send the claim email and tell the applicant, by toast, whether it went out.

    The details step does not use this: there the notice on the next page
    reports the outcome instead.
    """
    applicant = _unverified_applicant_of(app)
    if send_application_claim_email(request, applicant, is_submitted=app.is_submitted):
        messages.success(request, f"We've emailed a link to {applicant.email}.")
    else:
        messages.error(
            request,
            f"We couldn't email {applicant.email} just now. "
            "Try again in a little while.",
        )


def _send_claim_email_unless_live(
    request: HttpRequest, applicant: AnonymousApplicant, *, is_submitted: bool
) -> None:
    """Email a claim link unless the last one sent still works.

    The details step is the usual send. This covers an applicant who never got
    that one, or whose link expired while they were filling in the form; the
    notice on the next page reports the outcome.
    """
    if not applicant.claim_link_is_live:
        send_application_claim_email(request, applicant, is_submitted=is_submitted)


def application_status(request: HttpRequest, pk: UUID) -> HttpResponse:
    """Applicant status page.

    Renders the application's state, and the withdraw action while it is open.
    Only the application owner may view this page: another user gets 404 and a
    visitor is sent to log in. Ownership covers an anonymous session's own
    unverified application.

    A GET for an unclaimed draft is sent back to its form: there is nothing to
    say about a request that has not been made yet. A claimed draft renders
    here instead, so its applicant can withdraw it or carry on filling it in.

    POST, for an unverified application, sends the claim email again. It
    serves a draft too: the redirect goes back to the page in `next`, the one
    the resend came from, or here, which carries a draft on to its form. The page says whether an email has gone out at all, so an
    applicant whose first one was skipped or lost is never left waiting for it.
    An HTMX POST comes from the claim link notice and gets the notice back,
    saying whether this send went out.
    """
    found = _owned_application(request, _status_applications(request), pk)
    if isinstance(found, HttpResponse):
        return found
    app = found
    if request.method == "POST":
        if request.headers.get("HX-Request") == "true":
            sent = send_application_claim_email(
                request, _unverified_applicant_of(app), is_submitted=app.is_submitted
            )
            return _render_claim_link_notice(
                request,
                app,
                ApplicantEmailForm(request=request),
                resend="sent" if sent else "failed",
            )
        _report_claim_email(request, app)
        return redirect(
            _posted_next_url(request)
            or reverse("course_applications:status", kwargs={"pk": app.pk})
        )
    if (
        app.state == CourseApplication.State.DRAFT
        and app.user_id is None
        and app.form_progress is not None
    ):
        return redirect(_resume_url(app, app.form_progress))
    return _render_status(
        request,
        app,
        ApplicantEmailForm(request=request)
        if app.unverified_applicant is not None
        else None,
    )


@require_POST
def withdraw_application(request: HttpRequest, pk: UUID) -> HttpResponse:
    """Close the applicant's own open application.

    Only a claimed application can be withdrawn: an unclaimed one gets a
    404, because its applicant has not yet proven the address.
    """
    status_url = reverse("course_applications:status", kwargs={"pk": pk})
    found = _owned_application(
        request, _status_applications(request), pk, next_url=status_url
    )
    if isinstance(found, HttpResponse):
        return found
    if not found.is_email_verified:
        raise Http404
    try:
        transitions.withdraw_application(found)
    except ApplicationStateError:
        messages.info(request, "This application can no longer be withdrawn.")
    else:
        messages.success(request, "Application withdrawn.")
    return redirect(status_url)


def _posted_next_url(request: HttpRequest) -> str:
    """The same-site page in the POST's `next`, or "" for none or any other."""
    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return next_url
    return ""


def _claim_link_notice_context(
    request: HttpRequest, app: CourseApplication
) -> dict[str, object]:
    """What the claim link notice reads beyond the application: the empty
    change-address form, for an application that has an unproven address."""
    if app.unverified_applicant is None:
        return {}
    return {"email_form": ApplicantEmailForm(request=request)}


def _render_claim_link_notice(
    request: HttpRequest,
    app: CourseApplication,
    email_form: ApplicantEmailForm,
    *,
    resend: Literal["sent", "failed", ""] = "",
    status: int = 200,
) -> HttpResponse:
    """The notice alone, for its own HTMX forms to swap in for it.

    `resend` is the outcome of a Send again just made, which the notice
    reports in place of its usual message. The forms inside it post `next`
    back, the page the notice sits on, not this request's URL.
    """
    return render(
        request,
        "course_applications/partials/claim_link_notice.html",
        {
            "application": app,
            "email_form": email_form,
            "resend": resend,
            "notice_next_url": _posted_next_url(request)
            or reverse("course_applications:status", kwargs={"pk": app.pk}),
        },
        status=status,
    )


def _htmx_rate_limited(request: HttpRequest, app: CourseApplication) -> HttpResponse:
    """A 429 the notice can swap in: htmx drops an error page, but swaps a
    response that carries a toast."""
    messages.error(
        request,
        "That address has had too many emails in the last hour. "
        "Try again in a little while.",
    )
    return _render_claim_link_notice(
        request, app, ApplicantEmailForm(request=request), status=429
    )


def _render_status(
    request: HttpRequest,
    app: CourseApplication,
    email_form: ApplicantEmailForm | None,
    *,
    status: int = 200,
) -> HttpResponse:
    context: dict[str, object] = {
        "application": app,
        "email_form": email_form,
        "status_url": reverse("course_applications:status", kwargs={"pk": app.pk}),
        "resume_url": None,
        "current_application_url": None,
    }
    if app.state in CLOSED_STATES and app.user is not None:
        # An applicant who has applied again goes to that application, not
        # back through apply.
        current = get_application_for_course(user=app.user, course=app.course)
        if current is not None and current.state in ACTIVE_STATES:
            context["current_application_url"] = reverse(
                "course_applications:status", kwargs={"pk": current.pk}
            )
    if app.state == CourseApplication.State.DRAFT and app.form_progress is not None:
        context["resume_url"] = _resume_url(app, app.form_progress)
        counts = answered_counts(app.form_progress, [], current_path(app.form_progress))
        context["answered_count"] = counts["answered_count"]
        context["total_question_count"] = counts["total_question_count"]
    return render(
        request, "course_applications/application_status.html", context, status=status
    )


@require_POST
def change_applicant_email(request: HttpRequest, pk: UUID) -> HttpResponse:
    """Move an unverified application to another address.

    The old address was never proven, so it hears nothing. Every link sent to
    it stops working and one new link goes to the new address.

    An HTMX POST comes from the claim link notice on a draft's pages and gets
    the notice back, which says itself whether the new link went out. Any
    other POST comes from the status page and goes back to it, reporting by
    toast.
    """
    status_url = reverse("course_applications:status", kwargs={"pk": pk})
    # A visitor whose session ended is sent to log in and then to the status
    # page, not back to this POST-only URL.
    found = _owned_application(
        request, _status_applications(request), pk, next_url=status_url
    )
    if isinstance(found, HttpResponse):
        return found
    app = found
    applicant = _unverified_applicant_of(app)
    is_htmx = request.headers.get("HX-Request") == "true"
    limit = _AddressLimit.for_post(
        request, request.POST.get("email", ""), applicant.email
    )
    refused = limit.refuse_if_exhausted()
    if refused is not None:
        return _htmx_rate_limited(request, app) if is_htmx else refused
    form = ApplicantEmailForm(request.POST, request=request)
    if form.is_valid():
        limited = limit.spend()
        if limited is not None:
            return _htmx_rate_limited(request, app) if is_htmx else limited
        if update_applicant_email(applicant, form.cleaned_data["email"]):
            if is_htmx:
                send_application_claim_email(
                    request, applicant, is_submitted=app.is_submitted
                )
            else:
                _report_claim_email(request, app)
        else:
            messages.info(
                request,
                f"{applicant.email} is already the address on this application. "
                "Didn't get the email? Send it again.",
            )
        if is_htmx:
            return _render_claim_link_notice(
                request, app, ApplicantEmailForm(request=request)
            )
        return redirect(_posted_next_url(request) or status_url)
    if tripped_honeypot(form):
        limit.spend_for_honeypot()
    if is_htmx:
        return _render_claim_link_notice(request, app, form, status=422)
    return _render_status(request, app, form, status=422)


def _anonymous_applications_allowed(course: Course) -> bool:
    """Only an application-gated course takes applications from a visitor.

    Any other course is entered by signing up, so a visitor applying to one
    is sent to the auth page the way every acquisition call to action does.
    """
    backend = get_course_access_backend()
    return backend.get_access_type(course=course) == APPLICATION_GATED


def _coming_soon_redirect(course: Course) -> HttpResponse | None:
    """Coming-soon courses are not enrollable: the detail page's express-interest
    call to action is the only thing on offer. Honours the dev/staging override
    that previews such a course as visible."""
    if not is_coming_soon_for_display(course):
        return None
    return redirect(page_link("course_detail", course_slug=course.slug))


def _anonymous_apply(request: HttpRequest, course: Course) -> HttpResponse:
    if not _anonymous_applications_allowed(course):
        return redirect_to_acquisition_auth(request)
    applicant = anonymous_applicant_for_course(request, course)
    app = application_of(applicant) if applicant is not None else None
    # An existing application is always reachable, so this precedes the
    # coming-soon redirect just as it does for a signed-in applicant.
    if app is not None:
        if app.state == CourseApplication.State.DRAFT and app.form_progress is not None:
            return redirect(_resume_url(app, app.form_progress))
        return redirect("course_applications:status", pk=app.pk)
    coming_soon = _coming_soon_redirect(course)
    if coming_soon is not None:
        return coming_soon
    if applicant is None:
        return redirect(
            "course_applications:applicant_details", course_slug=course.slug
        )
    if _application_form(course) is not None or request.method == "POST":
        app, _ = _start_application(course, anonymous_applicant=applicant)
        if app.form_progress is not None:
            # The course gained a form after the details step, so there is a
            # sitting to fill in before anything is submitted.
            allow_anonymous_form_progress(request, app.form_progress)
            _send_claim_email_unless_live(request, applicant, is_submitted=False)
            return redirect(_resume_url(app, app.form_progress))
        record_application_submitted(request, course)
        send_application_claim_email(request, applicant, is_submitted=True)
        return redirect("course_applications:status", pk=app.pk)
    return render(
        request,
        "course_applications/apply.html",
        {
            "course": course,
            "previous_page_url": reverse(
                "course_applications:applicant_details",
                kwargs={"course_slug": course.slug},
            ),
        },
    )


DETAILS_RATE_LIMIT_ACTION = "application_details"
# How long two overlapping first POSTs from one visitor count as one.
DETAILS_IN_FLIGHT_SECONDS = 10


def _details_in_flight_key(request: HttpRequest, course: Course, email: str) -> str:
    """One cache key per visitor-and-address pair, with nothing readable in it.

    The address, the IP and the session together: a double click comes from
    one browser, and two people sharing an address on different networks are
    not one. Hashed because the production cache is a database table whose
    rows outlive their expiry, so the plain pair would sit there in clear
    text, and because a long address would push the key past the column.
    """
    fingerprint = ":".join(
        (
            str(course.pk),
            email,
            get_client_ip_or_none(request) or "",
            request.session.session_key or "",
        )
    )
    digest = salted_hmac(
        "course_applications.details_in_flight", fingerprint
    ).hexdigest()
    return f"course_applications:details:{digest[:32]}"


@dataclass(frozen=True)
class _AddressLimit:
    """The per-address `application_details` bucket one POST would spend.

    Tested before validation, so nothing is written for an exhausted address,
    and spent after it, so a typo or a name-only change costs nothing. The
    bucket is shared by everyone who posts the address, so a POST that would
    not spend it is never refused. A honeypot trip always spends it, changed
    address or not: a bot pays for every attempt.

    With no client IP the per-IP rates cannot apply, so only the per-address
    ones do, and the visitor can still apply.
    """

    request: HttpRequest
    key: str
    would_spend: bool
    has_client_ip: bool

    @classmethod
    def for_post(
        cls, request: HttpRequest, posted_email: str, previous_email: str | None
    ) -> _AddressLimit:
        site = get_cached_site(request)
        if not isinstance(site, Site):
            # A host that resolves no Site could not save the applicant either.
            raise Http404
        return cls(
            request,
            email_rate_limit_key(site, posted_email),
            normalise_email(posted_email) != previous_email,
            _has_client_ip(request),
        )

    def refuse_if_exhausted(self) -> HttpResponse | None:
        if not self.would_spend:
            return None
        allowed = self._consume(dry_run=True)
        return None if allowed else ratelimit.respond_429(self.request)

    def spend(self) -> HttpResponse | None:
        if not self.would_spend:
            return None
        return None if self._consume() else ratelimit.respond_429(self.request)

    def spend_for_honeypot(self) -> None:
        self._consume()

    def _consume(self, dry_run: bool = False) -> bool:
        if self.has_client_ip:
            allowed: bool = ratelimit.consume(
                self.request,
                action=DETAILS_RATE_LIMIT_ACTION,
                key=self.key,
                dry_run=dry_run,
            )
            return allowed
        # allauth's public consume applies every configured rate, the per-IP ones
        # included, so the per-address rates alone go through its internal one.
        configured = allauth_account_settings.RATE_LIMITS or {}
        rates = configured.get(DETAILS_RATE_LIMIT_ACTION) or ""
        per_address = ",".join(
            rate.strip()
            for rate in rates.split(",")
            if rate.strip() and allauth_ratelimit.parse_rate(rate.strip()).per != "ip"
        )
        usage = allauth_ratelimit.consume(
            self.request,
            action=DETAILS_RATE_LIMIT_ACTION,
            config={DETAILS_RATE_LIMIT_ACTION: per_address},
            key=self.key,
            dry_run=dry_run,
        )
        return usage is not None


def _has_client_ip(request: HttpRequest) -> bool:
    try:
        get_adapter().get_client_ip(request)
    except ClientIPUnavailable:
        return False
    return True


def applicant_details(request: HttpRequest, course_slug: str) -> HttpResponse:
    """The step before the form that asks an anonymous visitor who they are.

    The rate limit guards the address that will receive a claim email, so it
    is spent when an applicant is created or re-addressed, and on a honeypot
    trip, never on a typo or a name change. A POST that would spend an
    exhausted bucket is refused before validation, so nothing is written for
    a limited address. A POST that would not spend it is never refused: the
    bucket is shared by everyone who posts that address, and the applicant
    who already holds it must still be able to correct their name.
    """
    if request.user.is_authenticated:
        return redirect("course_applications:apply", course_slug=course_slug)
    course = get_object_or_404(Course, slug=course_slug)
    raise_404_if_unavailable(request.user, course)
    if not _anonymous_applications_allowed(course):
        return redirect_to_acquisition_auth(request)
    applicant = anonymous_applicant_for_course(request, course)
    app = application_of(applicant) if applicant is not None else None
    if app is not None and app.state != CourseApplication.State.DRAFT:
        return redirect("course_applications:status", pk=app.pk)
    if app is None:
        coming_soon = _coming_soon_redirect(course)
        if coming_soon is not None:
            return coming_soon
    instance = applicant if applicant is not None else AnonymousApplicant(course=course)
    status = 200
    if request.method == "POST":
        # Read before validation: a ModelForm writes its cleaned data onto the
        # instance while validating, so afterwards the two always agree.
        previous_email = applicant.email if applicant is not None else None
        limit = _AddressLimit.for_post(
            request, request.POST.get("email", ""), previous_email
        )
        refused = limit.refuse_if_exhausted()
        if refused is not None:
            return refused
        form = ApplicantDetailsForm(request.POST, request=request, instance=instance)
        if form.is_valid():
            email: str = form.cleaned_data["email"]
            limited = limit.spend()
            if limited is not None:
                return limited
            if applicant is None and not cache.add(
                _details_in_flight_key(request, course, email),
                1,
                DETAILS_IN_FLIGHT_SECONDS,
            ):
                # A double-clicked Next: the first POST is making the applicant,
                # and the GET this sends will pick that one up from the session.
                return redirect(
                    "course_applications:applicant_details", course_slug=course.slug
                )
            # A new applicant gets its first link. An existing one gets a link
            # only when the address really changed in the database: a second
            # POST of the same new address finds it stored and sends nothing.
            address_changed = applicant is None
            if applicant is not None and email != previous_email:
                # The one helper that invalidates the links sent to the old
                # address. It reads the stored row, not the instance validation
                # wrote the posted address onto, and the form's save leaves the
                # address to it.
                address_changed = update_applicant_email(applicant, email)
            applicant = form.save()
            remember_anonymous_applicant(request, applicant)
            if _application_form(course) is None:
                return redirect("course_applications:apply", course_slug=course.slug)
            app, _ = _start_application(course, anonymous_applicant=applicant)
            if app.form_progress is not None:
                allow_anonymous_form_progress(request, app.form_progress)
                if address_changed:
                    # The result is reported by the notice on the next page, not
                    # here: the applicant carries on into the form whether or not
                    # the email went out.
                    send_application_claim_email(request, applicant, is_submitted=False)
                return redirect(_resume_url(app, app.form_progress))
            return redirect("course_applications:status", pk=app.pk)
        if tripped_honeypot(form):
            limit.spend_for_honeypot()
        status = 422
    else:
        form = ApplicantDetailsForm(request=request, instance=instance)
    return render(
        request,
        "course_applications/applicant_details.html",
        {"course": course, "form": form},
        status=status,
    )


def _owned_application(
    request: HttpRequest,
    queryset: QuerySet[CourseApplication],
    pk: UUID,
    *,
    next_url: str | None = None,
) -> CourseApplication | HttpResponse:
    """The applicant's own application, or the response that stands in for it.

    A signed-in user who owns no such application gets 404. A visitor is sent
    to log in instead, whether or not the application exists: an owner whose
    session has ended is the usual case, and the login page returns them to
    `next_url`, which defaults to the requested page.
    """
    app = queryset.filter(pk=pk).first()
    if app is not None:
        return app
    if request.user.is_authenticated:
        raise Http404
    return redirect_to_auth(request, next_url=next_url or request.get_full_path())


def _owned_application_with_form(
    request: HttpRequest, pk: UUID
) -> tuple[CourseApplication, Form, FormProgress] | HttpResponse:
    """The applicant's own application, and the form sitting it actually has.

    Returns all three because an application with no sitting has no form pages
    to show, and 404 is the honest answer for a URL that names one.

    A visitor's session reaches the sitting only while the application is a
    draft. Once it is submitted or closed, the answers and files wait for
    whoever follows the claim link, not for the next person at the same
    computer.
    """
    found = _owned_application(
        request,
        owned_applications(request).select_related(
            "course", "form_progress__form", "anonymous_applicant"
        ),
        pk,
    )
    if isinstance(found, HttpResponse):
        return found
    app = found
    if app.form_progress is None or (
        app.user_id is None and app.state != CourseApplication.State.DRAFT
    ):
        raise Http404
    return app, app.form_progress.form, app.form_progress


def _page_url(app: CourseApplication, page_number: int) -> str:
    return reverse(
        "course_applications:form_page",
        kwargs={"pk": app.pk, "page_number": page_number},
    )


def _resume_url(app: CourseApplication, form_progress: FormProgress) -> str:
    """Where an unfinished sitting picks back up.

    A form with no pages has nothing to fill in, so the only place left to send
    the applicant is the page they submit from.
    """
    ensure_served_paper(form_progress)
    path = current_path(form_progress)
    if path.last_page_number() is None:
        return reverse("course_applications:check_answers", kwargs={"pk": app.pk})
    return _page_url(app, resume_page_number(form_progress, path))


# Query-string marker an Edit link from the check-your-answers page carries. A
# page reached with it saves and goes straight back there instead of advancing.
RETURN_TO_CHECK = "check"


def application_form_page(
    request: HttpRequest, pk: UUID, page_number: int
) -> HttpResponse:
    """One page of the application form.

    An application that is no longer a draft is read-only for its signed-in
    owner: its pages still render, so they can re-read what they said, but
    nothing more is written to it. A visitor's session reaches only a draft
    (see `_owned_application_with_form`).
    """
    owned = _owned_application_with_form(request, pk)
    if isinstance(owned, HttpResponse):
        return owned
    app, form, form_progress = owned
    ensure_served_paper(form_progress)
    path = sitting_path(form_progress)
    landing = off_path_landing(path, page_number)
    if landing is not None:
        return redirect(_page_url(app, landing))
    current = resolve_page(path, page_number)
    read_only = app.state != CourseApplication.State.DRAFT
    # The page form posts to its own URL, query string included, so the marker
    # survives both the save and a 422 re-render.
    return_to_check = request.GET.get("return") == RETURN_TO_CHECK

    def url_for_page(number: int) -> str:
        return _page_url(app, number)

    submission = PageSubmission()
    if request.method == "POST":
        if read_only:
            return redirect("course_applications:status", pk=app.pk)
        with transaction.atomic():
            # The row lock the transitions take: a withdraw or submit from
            # another tab cannot land between this check and the save.
            locked_state = (
                CourseApplication._base_manager.select_for_update()
                .values_list("state", flat=True)
                .get(pk=app.pk)
            )
            if locked_state != CourseApplication.State.DRAFT:
                return redirect("course_applications:status", pk=app.pk)
            submission = submit_page(current, request.POST, form_progress)
        # The answers just saved can change which pages come next, and so what
        # a rejected page's count and page-jump nav show.
        path = current_path(form_progress)
        if submission.accepted:
            if return_to_check:
                # The edit can open a page the applicant has never filled in;
                # walk them through its required questions before review.
                onward = first_page_number_with_unanswered_required(
                    path,
                    unanswered_required_in_form(form_progress, path),
                    after=page_number,
                )
                if onward is not None:
                    return redirect(f"{url_for_page(onward)}?return={RETURN_TO_CHECK}")
                return redirect("course_applications:check_answers", pk=app.pk)
            next_number = path.next_page_number(page_number)
            if next_number is not None:
                return redirect(url_for_page(next_number))
            return redirect("course_applications:check_answers", pk=app.pk)
        # A page's gate is on an earlier page, so the posted page is still on it.
        current = resolve_page(path, page_number)

    if not read_only:
        form_progress.record_page_reached(page_number, path)
    context = (
        page_context(
            form, current, form_progress, submission, url_for_page, read_only=read_only
        )
        | _claim_link_notice_context(request, app)
        | {
            "application": app,
            "course": app.course,
            "return_to_check": return_to_check,
            "check_answers_url": reverse(
                "course_applications:check_answers", kwargs={"pk": app.pk}
            ),
        }
    )
    if app.user_id is None and current.position == 1:
        context["previous_page_url"] = reverse(
            "course_applications:applicant_details",
            kwargs={"course_slug": app.course.slug},
        )
    return render_form_page(
        request, "course_applications/form_page.html", context, submission
    )


def application_check_answers(request: HttpRequest, pk: UUID) -> HttpResponse:
    """Everything the applicant has said, one card per page, and the one place
    they submit from.

    The whole-form check is what catches a required question on a page they
    never visited -- the per-page check cannot see those.
    """
    owned = _owned_application_with_form(request, pk)
    if isinstance(owned, HttpResponse):
        return owned
    app, _form, form_progress = owned
    can_submit = app.state == CourseApplication.State.DRAFT
    required_answers_error = ""

    ensure_served_paper(form_progress)
    # Fills the answers cache once; the path is computed from it, and
    # existing_answers_dict then reads from it, so the loop below makes no
    # per-row queries.
    prefetch_related_objects(
        [form_progress],
        "answers__question",
        "answers__question_version",
        "answers__selected_options",
        "answers__answer_file",
    )
    path = sitting_path(
        form_progress,
        {answer.question_id: answer for answer in form_progress.answers.all()},
    )

    if request.method == "POST" and can_submit:
        unanswered = unanswered_required_in_form(form_progress, path)
        if not unanswered:
            try:
                with transaction.atomic():
                    # Submitting first: a submit that loses a race raises
                    # before the sitting is touched and the block rolls back.
                    submit_application(app)
                    form_progress.complete()
            except ApplicationStateError:
                return redirect("course_applications:status", pk=app.pk)
            record_application_submitted(request, app.course)
            if not app.is_email_verified:
                if app.anonymous_applicant is not None:
                    _send_claim_email_unless_live(
                        request, app.anonymous_applicant, is_submitted=True
                    )
                return redirect("course_applications:status", pk=app.pk)
            messages.success(
                request,
                f"Your application for {app.course.title} has been submitted "
                "and is waiting for review.",
            )
            return redirect(page_link("dashboard"))
        required_answers_error = unanswered_required_message(unanswered, path)
    elif request.method == "POST":
        return redirect("course_applications:status", pk=app.pk)

    # An answer is shown on the version it was given on, so a question revised
    # since then still reads as the applicant saw it; unanswered rows show the
    # path's question, which a quiz-scored sitting's served paper pins to a version.
    answered = answered_questions(form_progress.answers.all())
    sections = []
    for position, (number, page) in enumerate(path.numbered_pages(), start=1):
        questions = path.questions_of(page)
        if not questions:
            continue
        answers = form_progress.existing_answers_dict(questions)
        rows = []
        for question in questions:
            answer = answers.get(question.id)
            shown = answered.get(question.id, question) if answer else question
            rows.append(
                {
                    "question": shown,
                    "answer": answer,
                    "selected_options": (
                        answered_options(answer, shown) if answer else []
                    ),
                }
            )
        sections.append(
            {
                "title": page.title,
                "number": position,
                "edit_url": f"{_page_url(app, number)}?return={RETURN_TO_CHECK}",
                "rows": rows,
            }
        )

    response = render(
        request,
        "course_applications/check_your_answers.html",
        {
            **_claim_link_notice_context(request, app),
            "application": app,
            "course": app.course,
            "sections": sections,
            "can_submit": can_submit,
            "required_answers_error": required_answers_error,
        },
        status=422 if required_answers_error else 200,
    )
    response["Cache-Control"] = "no-store"
    return response


def _render_claim(
    request: HttpRequest,
    claim_state: str,
    applicant: AnonymousApplicant | None = None,
    **extra: object,
) -> HttpResponse:
    response = render(
        request,
        "course_applications/claim.html",
        {
            "claim_state": claim_state,
            "course": applicant.course if applicant is not None else None,
            **extra,
        },
    )
    # The URL is a login token; nothing on this page may be cached against it.
    response["Cache-Control"] = "no-store"
    return response


def _signed_in_as_somebody_else(request: HttpRequest, owner: ClaimOwner | None) -> bool:
    if not request.user.is_authenticated:
        return False
    return owner is None or owner.user.pk != request.user.pk


def claim_application(request: HttpRequest, token: str) -> HttpResponse:
    """Follow the emailed link: confirm on GET, claim on POST.

    GET changes nothing because mail scanners fetch links. Every way the link
    can be unusable renders the same page, so a guessed or reused token learns
    nothing about who applied. The confirm page names the address and what
    confirming does to it, because the holder of the link already has the
    email it arrived in.
    """
    link = read_claim_token(token)
    application = application_of(link.applicant) if link is not None else None
    if link is None or link.applicant.claimed_at is not None or application is None:
        return _render_claim(request, "invalid")
    is_submitted = application.is_submitted
    if link.expired:
        if request.method == "POST":
            if send_application_claim_email(
                request, link.applicant, is_submitted=is_submitted
            ):
                return _render_claim(
                    request, "resent", link.applicant, is_submitted=is_submitted
                )
            return _render_claim(
                request,
                "expired",
                link.applicant,
                is_submitted=is_submitted,
                resend_failed=True,
            )
        return _render_claim(
            request, "expired", link.applicant, is_submitted=is_submitted
        )
    owner = resolve_claim_owner(link.applicant)
    if owner is not None and owner.user.site_id != link.applicant.site_id:
        return _render_claim(request, "invalid")
    if request.method != "POST":
        held = (
            get_application_for_course(user=owner.user, course=link.applicant.course)
            if owner is not None
            else None
        )
        # A closed incoming application attaches beside whatever the account
        # holds (see attach_to_user), so nothing is replaced or discarded.
        if held is not None and (
            held.state not in ACTIVE_STATES or application.state in CLOSED_STATES
        ):
            held = None
        held_application = (
            ""
            if held is None
            else (
                "draft" if held.state == CourseApplication.State.DRAFT else "submitted"
            )
        )
        return _render_claim(
            request,
            "confirm",
            link.applicant,
            applicant_email=link.applicant.email,
            is_submitted=is_submitted,
            is_decided=not application.is_open,
            held_application=held_application,
            returns_to_application=(
                not is_submitted and held_application != "submitted"
            ),
            sets_password=claim_sets_a_password(owner),
            signed_in_as=(
                cast(User, request.user).email
                if _signed_in_as_somebody_else(request, owner)
                else ""
            ),
        )
    # Claiming signs the person in, and sign-in refuses a request with no
    # client IP. Refusing here, before anything changes, keeps the application
    # in this session so the same link works once the edge sends the header.
    get_client_ip(request)
    adapter = get_adapter(request)
    if _signed_in_as_somebody_else(request, owner):
        # The confirm page said this would happen. Before the claim, because
        # signing out empties the session, and the sign-up analytics event a
        # new account records has to land in the session the claimant keeps.
        adapter.logout(request)
    outcome = attach_claimed_application(
        request, application, link_version=link.applicant.claim_link_version
    )
    if outcome is None:
        return _render_claim(request, "invalid")
    forget_anonymous_applicant(request, link.applicant)
    if not outcome.user.is_active:
        return redirect("account_login")
    if request.user.is_authenticated and request.user.pk != outcome.user.pk:
        # Only reachable if the owner changed between the two lookups; the
        # hand-over must not rest on login() noticing the other account.
        adapter.logout(request)
    # Logging in cycles the session key, so the anonymous session's identifier
    # never carries over into the signed-in one.
    adapter.login(request, outcome.user)
    status_url = reverse(
        "course_applications:status", kwargs={"pk": outcome.application.pk}
    )
    if outcome.must_set_password:
        return redirect(
            f"{reverse('account_set_password')}?{urlencode({'next': status_url})}"
        )
    return redirect(status_url)
