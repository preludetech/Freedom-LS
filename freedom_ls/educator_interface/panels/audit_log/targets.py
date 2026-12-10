"""The people an audit log entry names besides its target, and the words of its Target."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.contrib.sites.models import Site
from django.core.exceptions import ValidationError
from django.db.models import Model

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.audit_log.types import PersonSubject
from freedom_ls.audit_log.writer import subject_keys_for
from freedom_ls.educator_interface.paths import interface_path
from freedom_ls.learner_management.models import Learner
from freedom_ls.learner_management.queries import learners_visible_to
from freedom_ls.organisations.models import Organisation

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractBaseUser, AnonymousUser

PERSON_SUBJECT_MODELS: tuple[type[Learner], type[User]] = (Learner, User)

DELETED_PERSON_NAMES: dict[type[Learner] | type[User], str] = {
    Learner: "a deleted learner",
    User: "a deleted person",
}

TARGET_CONNECTOR = "for"


def _parsed_pk(model: type[Model], pk: str) -> str | None:
    """The pk as the model stores it, or None when the stored text is not one."""
    try:
        return str(model._meta.pk.to_python(pk))
    except ValidationError:
        return None


def _learner_subject(learners: dict[str, Learner], pk: str | None) -> PersonSubject:
    learner = None if pk is None else learners.get(pk)
    if learner is None:
        return PersonSubject(name=DELETED_PERSON_NAMES[Learner], user_pk=None)
    return PersonSubject(name=learner.user.display_name, user_pk=learner.user_id)


def _user_subject(users: dict[str, User], pk: str | None) -> PersonSubject:
    user = None if pk is None else users.get(pk)
    if user is None:
        return PersonSubject(name=DELETED_PERSON_NAMES[User], user_pk=None)
    return PersonSubject(name=user.display_name, user_pk=user.pk)


def attach_person_subjects(
    entries: Sequence[AuditLogEntry], *, site: Site | None = None
) -> None:
    """Set `person_subjects` on every entry, in subject order; empty for a person target.

    Reads `target_is_person`, so the caller marks person targets first.
    One query per person model for the whole batch. `site` is given only
    where the managers have no request site to filter by: the streamed CSV.
    """
    # A pk that does not parse names no row, so it reads as a deleted person
    # rather than failing the query for the whole page.
    keys = {
        entry.pk: []
        if entry.target_is_person
        else [
            (model, _parsed_pk(model, pk))
            for model, pk in subject_keys_for(entry.subjects, PERSON_SUBJECT_MODELS)
        ]
        for entry in entries
    }
    scope = {} if site is None else {"site": site}
    learner_pks = {
        pk
        for found in keys.values()
        for model, pk in found
        if model is Learner and pk is not None
    }
    user_pks = {
        pk
        for found in keys.values()
        for model, pk in found
        if model is User and pk is not None
    }
    # An empty set runs no query, so a page with no person subjects costs none.
    learners = {
        str(learner.pk): learner
        for learner in Learner.objects.filter(
            pk__in=learner_pks, **scope
        ).select_related("user")
    }
    users = {
        str(user.pk): user for user in User.objects.filter(pk__in=user_pks, **scope)
    }
    for entry in entries:
        entry.person_subjects = [
            _learner_subject(learners, pk)
            if model is Learner
            else _user_subject(users, pk)
            for model, pk in keys[entry.pk]
        ]


def link_person_subjects(
    entries: Sequence[AuditLogEntry],
    viewer: AbstractBaseUser | AnonymousUser,
    organisation: Organisation,
) -> None:
    """Set each existing person subject's learner page URL, when the viewer may open it.

    One visibility query answers both which learner a person is in this
    organisation and whether the viewer may see them. Only entries of the
    page's organisation link, so an entry with no organisation never does.
    """
    linkable = [
        subject
        for entry in entries
        if entry.organisation_id == organisation.pk
        for subject in entry.person_subjects
        if subject.user_pk is not None
    ]
    if not linkable:
        return
    learner_pk_by_user = dict(
        learners_visible_to(viewer, organisation, include_inactive=True)
        .filter(user_id__in={subject.user_pk for subject in linkable})
        .values_list("user_id", "pk")
    )
    for subject in linkable:
        learner_pk = (
            None if subject.user_pk is None else learner_pk_by_user.get(subject.user_pk)
        )
        if learner_pk is not None:
            subject.url = interface_path(organisation, f"learners/{learner_pk}")


@dataclass(frozen=True)
class TargetParts:
    label: str
    people: list[PersonSubject]

    @property
    def connector(self) -> str:
        return TARGET_CONNECTOR

    @property
    def more(self) -> int:
        """People after the first, which the cell counts rather than shows."""
        return max(len(self.people) - 1, 0)


def target_parts(entry: AuditLogEntry) -> TargetParts:
    people = [] if entry.target_is_person else entry.person_subjects
    return TargetParts(entry.target_label, people)


def target_text(entry: AuditLogEntry) -> str:
    """The Target as one line of text: every person named, where the cell shows one."""
    parts = target_parts(entry)
    if not parts.people:
        return parts.label
    return f"{parts.label} {parts.connector} {'; '.join(p.name for p in parts.people)}"
