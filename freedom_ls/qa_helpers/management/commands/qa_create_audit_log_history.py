"""Seed audit log history for the educator History tabs and the organisation Audit log.

Writes through the real services where they exist (add_to_cohort,
move_between_cohorts, remove_from_cohort, deactivate_learner,
reactivate_learner) and through the audit writer for the rest (a setup email
resend, and a bulk run of per-object entries plus its summary).

Builds, in one organisation:
- "Spring Intake Cohort" and "Summer Intake Cohort"
- learner Zinhle Dlamini with 5 history entries (description, reason, neither,
  and a system reactivation)
- 56 bulk learners added to Spring Intake Cohort in one bulk run with a reason,
  so the audit log row lists 50 entries and "and 6 more"
- two more cohort members, one later removed
- an entry by Marcus Ellis, whose user is then deleted

Without ``--organisation-slug`` everything is built in Your Brand. Audit entries are
append-only, so a second run writes nothing: it reports that the history is already
seeded when "Spring Intake Cohort" already exists in the organisation.

Usage:
    uv run python manage.py qa_create_audit_log_history
    uv run python manage.py qa_create_audit_log_history --organisation-slug demodev
"""

from __future__ import annotations

import itertools
import re
import unicodedata
from typing import cast
from uuid import UUID, uuid4

import djclick as click
from allauth.account.models import EmailAddress

from django.db import transaction

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.audit_log.writer import record_entry, record_run_summary
from freedom_ls.learner_management.factories import CohortFactory, LearnerFactory
from freedom_ls.learner_management.learner_actions import (
    _add_membership,
    add_to_cohort,
    deactivate_learner,
    move_between_cohorts,
    reactivate_learner,
    record_learner_entry,
    remove_from_cohort,
)
from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_report_cohort import (
    _name_for,
)
from freedom_ls.qa_helpers.seed_defaults import (
    SEED_ORGANISATION_DEFAULT_LABEL,
    default_seed_site,
    seed_organisation,
)
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation

PASSWORD = "testpass123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential
COHORT_NAME = "Spring Intake Cohort"
OTHER_COHORT_NAME = "Summer Intake Cohort"
EMAIL_DOMAIN = "yourbrand.test"
BULK_COUNT = 56
BULK_REASON = "Spring intake enrolment from the registrar's list"
DEACTIVATION_REASON = "Left the programme after the March intake"
# Addresses the user manual's persona map gives the learners of other flows. A bulk
# learner with one of them would be the same account as that flow's learner.
PERSONA_MAP_EMAILS = frozenset({"ines.duarte@yourbrand.test"})


def _email_for(first: str, last: str) -> str:
    """first.last@yourbrand.test, with accents and spaces removed."""
    ascii_parts = [
        re.sub(
            r"[^a-z0-9-]",
            "",
            unicodedata.normalize("NFKD", part)
            .encode("ascii", "ignore")
            .decode()
            .lower(),
        )
        for part in (first, last)
    ]
    return f"{ascii_parts[0]}.{ascii_parts[1]}@{EMAIL_DOMAIN}"


def _bulk_names() -> list[tuple[str, str]]:
    """BULK_COUNT names in `_name_for` order, leaving out any with a persona's address."""
    names = (_name_for(n) for n in itertools.count(1))
    return list(
        itertools.islice(
            (name for name in names if _email_for(*name) not in PERSONA_MAP_EMAILS),
            BULK_COUNT,
        )
    )


def _user(organisation: Organisation, first: str, last: str) -> User:
    """The user with this name's email, created with a verified address when absent."""
    email = _email_for(first, last)
    existing = User._base_manager.filter(site=organisation.site, email=email).first()
    if existing is not None:
        return existing
    user = cast(
        User,
        UserFactory(
            site=organisation.site,
            email=email,
            first_name=first,
            last_name=last,
            password=PASSWORD,
        ),
    )
    EmailAddress.objects.create(user=user, email=email, verified=True, primary=True)
    return user


def _learner(organisation: Organisation, first: str, last: str) -> Learner:
    return cast(
        Learner,
        LearnerFactory(
            user=_user(organisation, first, last),
            organisation=organisation,
            site=organisation.site,
        ),
    )


def _record_run_entry(
    learner: Learner, cohort: Cohort, actor: User, run_id: UUID
) -> None:
    """One per-object entry of the bulk run."""
    record_entry(
        action="cohort_membership.added",
        actor=actor,
        target=learner,
        target_label=learner.user.display_name,
        organisation=learner.organisation,
        subjects=[cohort],
        details={"cohort": cohort.name},
        run_id=run_id,
    )


@click.command()
@click.option(
    "--organisation-slug", default=None, show_default=SEED_ORGANISATION_DEFAULT_LABEL
)
@click.option("--admin-email", default="demodev@email.com", show_default=True)
def command(organisation_slug: str | None, admin_email: str) -> None:
    seed_site = default_seed_site()
    organisation = (
        ensure_your_brand_organisation(seed_site)
        if organisation_slug is None
        else seed_organisation(seed_site, organisation_slug)
    )
    site = organisation.site
    if Cohort._base_manager.filter(
        organisation=organisation, name=COHORT_NAME
    ).exists():
        click.echo(
            f"The audit log history is already seeded in {organisation.slug}: "
            f"{COHORT_NAME!r} exists and audit entries are append-only."
        )
        return
    admin = User._base_manager.get(email=admin_email, site=site)

    with transaction.atomic():
        educator = _user(organisation, "Priya", "Naidoo")
        cohort = cast(
            Cohort,
            CohortFactory(site=site, organisation=organisation, name=COHORT_NAME),
        )
        other = cast(
            Cohort,
            CohortFactory(site=site, organisation=organisation, name=OTHER_COHORT_NAME),
        )

        # The learner: description, neither, move, reason, system.
        zinhle = _learner(organisation, "Zinhle", "Dlamini")
        add_to_cohort(zinhle, cohort, actor=admin)
        record_learner_entry(zinhle, "learner.setup_email_resent", admin)
        move_between_cohorts(zinhle, cohort, other, actor=educator)
        deactivate_learner(zinhle, actor=educator, reason=DEACTIVATION_REASON)
        reactivate_learner(zinhle, actor=None)

        # Two more members by hand, one later removed.
        tomas = _learner(organisation, "Tomas", "Berg")
        lina = _learner(organisation, "Lina", "Haddad")
        add_to_cohort(tomas, cohort, actor=educator)
        add_to_cohort(lina, cohort, actor=admin)
        remove_from_cohort(lina, cohort, actor=admin, reason="Enrolled in error")

        # An actor whose account is later deleted.
        gone = _user(organisation, "Marcus", "Ellis")
        kwesi = _learner(organisation, "Kwesi", "Asante")
        add_to_cohort(kwesi, cohort, actor=gone)

        # One bulk run: per-object entries sharing a run_id, then the summary.
        run_id = uuid4()
        for name in _bulk_names():
            learner = _learner(organisation, *name)
            _add_membership(learner, cohort)
            _record_run_entry(learner, cohort, admin, run_id)
        record_run_summary(
            action="bulk_action.completed",
            run_id=run_id,
            organisation=organisation,
            actor=admin,
            counts={"changed": BULK_COUNT, "skipped": 0, "failed": 0},
            reason=BULK_REASON,
            bulk_action="cohort_membership.added",
        )

    deleted = gone.delete()
    click.echo(f"Deleted Marcus Ellis's user: {deleted}")
    click.echo(f"Learner Zinhle Dlamini pk={zinhle.pk}")
    click.echo(
        f"Cohort {COHORT_NAME} pk={cohort.pk}; {OTHER_COHORT_NAME} pk={other.pk}"
    )
    click.echo(f"Bulk run_id={run_id}")
