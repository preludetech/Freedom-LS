"""Reconciling a rule with the registrations it owns.

The work is split into a read that classifies what would change and a write
that applies it, so a caller can inspect the changes without making them.
Every query names its site: evaluation runs in a task with no request for the
site-aware manager to read.

A registration's is_active is written with save(), under `engine_writes`, so
the progress and webhook receivers run for the engine's changes as they do for
anyone else's. The marker is how the detach receiver tells them apart.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, replace
from datetime import datetime
from uuid import UUID

from django.db import IntegrityError, transaction
from django.db.models import OuterRef, Q, QuerySet
from django.utils import timezone

from freedom_ls.audit_log.writer import RunSummaries
from freedom_ls.course_recommendations.models import RecommendedCourse
from freedom_ls.course_recommendations.queries import lock_users
from freedom_ls.hr_attributes.models import OrganisationHRSettings
from freedom_ls.learner_management.learner_actions import record_learner_entry
from freedom_ls.learner_management.models import Learner, LearnerCourseRegistration
from freedom_ls.learner_management.queries import (
    NOT_SUPERSEDED,
    is_course_open_to_organisation,
    registered_course_pairs,
)
from freedom_ls.learner_progress.queries import started_course_exists
from freedom_ls.registration_rules.config import config
from freedom_ls.registration_rules.kinds import RuleState
from freedom_ls.registration_rules.loader import get_rule_kind
from freedom_ls.registration_rules.models import (
    RegistrationRule,
    RuleRecommendation,
    RuleRegistration,
)

_engine_writing: ContextVar[bool] = ContextVar("engine_writing", default=False)


@contextmanager
def engine_writes() -> Iterator[None]:
    """Mark the saves inside as the engine's own."""
    token = _engine_writing.set(True)
    try:
        yield
    finally:
        _engine_writing.reset(token)


def is_engine_write() -> bool:
    return _engine_writing.get()


@dataclass(frozen=True)
class HandOver:
    learner_id: UUID
    rule_id: UUID
    rule_name: str


@dataclass(frozen=True)
class RuleChanges:
    """What one rule would change for the learners in scope, by learner pk."""

    register: tuple[UUID, ...] = ()
    reactivate: tuple[UUID, ...] = ()
    retract: tuple[UUID, ...] = ()
    hand_over: tuple[HandOver, ...] = ()
    kept_started: tuple[UUID, ...] = ()


@dataclass(frozen=True)
class SharedRecommendation:
    """A recommendation the rule holds alongside other rules, which stays when it lets go."""

    user_id: int
    other_rule_names: tuple[str, ...]


@dataclass(frozen=True)
class RecommendationChanges:
    """What one recommend rule would change for the users in scope, by user pk."""

    recommend: tuple[int, ...] = ()
    add_rule_recommendation: tuple[int, ...] = ()
    remove: tuple[int, ...] = ()
    drop_rule_recommendation: tuple[SharedRecommendation, ...] = ()


@dataclass(frozen=True)
class EvaluationResult:
    registered: tuple[UUID, ...] = ()
    reactivated: tuple[UUID, ...] = ()
    retracted: tuple[UUID, ...] = ()
    recommended: tuple[int, ...] = ()
    recommendations_removed: tuple[int, ...] = ()

    def merged_with(self, other: EvaluationResult) -> EvaluationResult:
        return EvaluationResult(
            registered=self.registered + other.registered,
            reactivated=self.reactivated + other.reactivated,
            retracted=self.retracted + other.retracted,
            recommended=self.recommended + other.recommended,
            recommendations_removed=self.recommendations_removed
            + other.recommendations_removed,
        )


def rules_enabled_for(organisation_id: UUID) -> bool:
    """The organisation's switch. No settings row means off."""
    return OrganisationHRSettings._base_manager.filter(
        organisation_id=organisation_id, registration_rules_enabled=True
    ).exists()


def switched_on(rules: Iterable[RegistrationRule]) -> Iterator[RegistrationRule]:
    """The rules whose organisation's switch is on, read once per organisation.

    A learner who moved still holds the old organisation's rows, and that
    organisation has its own switch.
    """
    switches: dict[UUID, bool] = {}
    for rule in rules:
        if rule.organisation_id not in switches:
            switches[rule.organisation_id] = rules_enabled_for(rule.organisation_id)
        if switches[rule.organisation_id]:
            yield rule


def classify_rule_changes(
    rule: RegistrationRule,
    state: RuleState,
    learner_ids: Sequence[UUID] | None = None,
) -> RuleChanges:
    """Compare the rule's match with the course's registrations. Reads only.

    `state` may differ from the saved rule: a caller can pass unsaved input
    as a state while ownership still comes from the saved rows.
    """
    matching = get_rule_kind(rule.kind).matching_learners(state)
    # Only the current run counts: a learner whose current run is a restart
    # registration is registered by someone else, and a superseded row is
    # never reactivated, retracted or handed over.
    registrations = LearnerCourseRegistration._base_manager.filter(
        NOT_SUPERSEDED, site_id=state.site_id, course_id=state.course_id
    )
    if learner_ids is not None:
        matching = matching.filter(pk__in=learner_ids)
        registrations = registrations.filter(learner_id__in=learner_ids)
    matching_ids = set(matching.values_list("pk", flat=True))
    rows = list(
        registrations.values_list(
            "learner_id",
            "is_active",
            "rule_registration__rule_id",
            "rule_registration__is_retracted",
        )
    )
    registered_ids = {learner_id for learner_id, *_ in rows}
    # Register the matching learners who have no registration row at all. Any
    # existing row, active or not, belongs to someone else unless a rule made it.
    register = sorted(matching_ids - registered_ids)
    # A retracted row owned by a rule whose learner matches again.
    reactivate = sorted(
        learner_id
        for learner_id, is_active, owner_id, is_retracted in rows
        if learner_id in matching_ids and is_retracted
    )
    # Owned by this rule, active, and no longer matching.
    candidates = sorted(
        learner_id
        for learner_id, is_active, owner_id, is_retracted in rows
        if owner_id == rule.pk and is_active and learner_id not in matching_ids
    )
    hand_over = _hand_overs(rule, state, candidates)
    remaining = [learner_id for learner_id in candidates if learner_id not in hand_over]
    started = set(
        Learner._base_manager.filter(site_id=state.site_id, pk__in=remaining)
        .filter(started_course_exists(OuterRef("pk"), state.course_id))
        .values_list("pk", flat=True)
    )
    retract = [learner_id for learner_id in remaining if learner_id not in started]
    return RuleChanges(
        register=tuple(register),
        reactivate=tuple(reactivate),
        retract=tuple(retract),
        hand_over=tuple(
            hand_over[learner_id]
            for learner_id in candidates
            if learner_id in hand_over
        ),
        kept_started=tuple(sorted(started)),
    )


def _hand_overs(
    rule: RegistrationRule, state: RuleState, learner_ids: Sequence[UUID]
) -> dict[UUID, HandOver]:
    """Which other enabled rule on the course takes each learner this rule lets go of.

    Rules of every organisation are tried: a learner who moved is matched only
    by their new organisation's rules, which may take the registration over.
    Rules are tried in name order so two runs hand the same learner to the
    same rule.
    """
    others = (
        RegistrationRule._base_manager.filter(
            site_id=state.site_id,
            course_id=state.course_id,
            is_enabled=True,
            outcome=RegistrationRule.Outcome.REGISTER,
        )
        .exclude(pk=rule.pk)
        .order_by("name", "pk")
    )
    remaining = set(learner_ids)
    taken: dict[UUID, HandOver] = {}
    for other in switched_on(others):
        if not remaining:
            break
        matched = get_rule_kind(other.kind).matching_learners(
            RuleState.from_rule(other)
        )
        for learner_id in matched.filter(pk__in=remaining).values_list("pk", flat=True):
            taken[learner_id] = HandOver(learner_id, other.pk, other.name)
            remaining.discard(learner_id)
    return taken


def _record_rule_entries(
    rule: RegistrationRule,
    written: Sequence[tuple[str, Sequence[UUID]]],
    run: RunSummaries | None,
) -> None:
    """One registration entry per row the rule wrote, as the system, naming the rule.

    `written` pairs each action with the learners whose rows it wrote. The
    learners load in one query, naming the site because a task has no request.
    A learner who moved is recorded and counted under their own organisation.
    """
    learner_ids = {learner_id for _, ids in written for learner_id in ids}
    if not learner_ids:
        return
    learners = {
        learner.pk: learner
        for learner in Learner._base_manager.filter(
            pk__in=learner_ids, site_id=rule.site_id
        ).select_related("user", "organisation", "site")
    }
    details = {
        "course": rule.course.title,
        "rule": rule.name,
        "rule_id": str(rule.pk),
    }
    for action, ids in written:
        for learner_id in ids:
            learner = learners[learner_id]
            record_learner_entry(
                learner,
                action,
                None,
                details=details,
                run_id=run.run_id if run else None,
            )
            if run:
                run.count(action, learner.organisation)


def apply_rule_changes(
    rule: RegistrationRule,
    changes: RuleChanges,
    *,
    run: RunSummaries | None = None,
) -> EvaluationResult:
    """Write the changes, in learner-pk order, with explicit site ids throughout.

    Each row written gets a registration entry, counted on `run` when given.
    """
    # A course's organisations can change after the rule was saved; a learner the
    # course is no longer open to is skipped, not registered or reactivated.
    if rule.course.is_retired or not is_course_open_to_organisation(
        rule.course, rule.organisation
    ):
        changes = replace(changes, register=(), reactivate=())
    registered: list[UUID] = []
    for learner_id in changes.register:
        try:
            # A savepoint per row: a learner registered by someone else between
            # the read and this write hits the unique constraint, and only this
            # row rolls back. Theirs stands; a rule never takes over a row.
            with transaction.atomic():
                registration = LearnerCourseRegistration(
                    site_id=rule.site_id,
                    learner_id=learner_id,
                    course_id=rule.course_id,
                    is_active=True,
                    self_registered=False,
                )
                # Not bulk_create: the progress record and the
                # registration.added announcement hang off post_save.
                registration.save()
                RuleRegistration._base_manager.create(
                    site_id=rule.site_id,
                    registration=registration,
                    rule=rule,
                    rule_name=rule.name,
                )
        except IntegrityError:
            continue
        registered.append(learner_id)

    # Reactivate. post_save announces registration.reactivated and notifies
    # nobody: a reactivation is news to integrators, not to the learner.
    reactivated = _set_is_active(
        LearnerCourseRegistration._base_manager.filter(
            NOT_SUPERSEDED,
            site_id=rule.site_id,
            course_id=rule.course_id,
            learner_id__in=changes.reactivate,
            rule_registration__is_retracted=True,
            is_active=False,
        ),
        True,
    )
    RuleRegistration._base_manager.filter(
        site_id=rule.site_id,
        registration__superseded_at__isnull=True,
        registration__course_id=rule.course_id,
        registration__learner_id__in=changes.reactivate,
        is_retracted=True,
    ).update(rule=rule, rule_name=rule.name, is_retracted=False)

    for hand_over in changes.hand_over:
        RuleRegistration._base_manager.filter(
            site_id=rule.site_id,
            registration__superseded_at__isnull=True,
            registration__course_id=rule.course_id,
            registration__learner_id=hand_over.learner_id,
            rule=rule,
        ).update(rule_id=hand_over.rule_id, rule_name=hand_over.rule_name)

    # Retract: the started check is re-run here, inside the batch's
    # transaction, so a learner who opened the course since the classifying
    # read keeps it.
    retracted = _set_is_active(
        LearnerCourseRegistration._base_manager.filter(
            NOT_SUPERSEDED,
            site_id=rule.site_id,
            course_id=rule.course_id,
            learner_id__in=changes.retract,
            rule_registration__rule=rule,
            is_active=True,
        ).filter(~started_course_exists(OuterRef("learner_id"), rule.course_id)),
        False,
    )
    RuleRegistration._base_manager.filter(
        site_id=rule.site_id,
        registration__in=[registration.pk for registration in retracted],
    ).update(is_retracted=True)
    reactivated_ids = tuple(
        sorted(registration.learner_id for registration in reactivated)
    )
    retracted_ids = tuple(sorted(registration.learner_id for registration in retracted))
    _record_rule_entries(
        rule,
        [
            ("registration.added", registered),
            ("registration.reactivated", reactivated_ids),
            ("registration.deactivated", retracted_ids),
        ],
        run,
    )
    return EvaluationResult(
        registered=tuple(registered),
        reactivated=reactivated_ids,
        retracted=retracted_ids,
    )


def _registered_users(
    site_id: int, course_id: UUID, user_ids: Iterable[int]
) -> set[int]:
    """A registered user counts as not matching: the dashboard already shows them the course."""
    return {
        user_id
        for user_id, _ in registered_course_pairs(site_id, user_ids, [course_id])
    }


def classify_recommendation_changes(
    rule: RegistrationRule, state: RuleState, user_ids: Sequence[int] | None = None
) -> RecommendationChanges:
    """Compare the rule's match with the course's recommendations. Reads only."""
    matching = get_rule_kind(rule.kind).matching_learners(state)
    recommendations = RecommendedCourse._base_manager.filter(
        site_id=state.site_id, course_id=state.course_id
    )
    if user_ids is not None:
        matching = matching.filter(user_id__in=user_ids)
        recommendations = recommendations.filter(user_id__in=user_ids)
    matched = set(matching.values_list("user_id", flat=True))
    matched -= _registered_users(state.site_id, state.course_id, matched)
    # One entry per recommendation; a rule-made row appears once per rule, a
    # staff-made row once with None.
    rules_by_user: dict[int, dict[UUID | None, str | None]] = defaultdict(dict)
    for user_id, rule_id, rule_name in recommendations.values_list(
        "user_id", "rule_recommendations__rule_id", "rule_recommendations__rule__name"
    ):
        rules_by_user[user_id][rule_id] = rule_name
    recommend = sorted(matched - rules_by_user.keys())
    add_rule_recommendation: list[int] = []
    remove: list[int] = []
    drop: list[SharedRecommendation] = []
    for user_id in sorted(rules_by_user):
        names_by_rule = rules_by_user[user_id]
        rule_ids = set(names_by_rule)
        if None in rule_ids:
            continue  # staff-made: a rule neither joins nor removes it
        if user_id in matched:
            if rule.pk not in rule_ids:
                add_rule_recommendation.append(user_id)
        elif rule_ids == {rule.pk}:
            remove.append(user_id)
        elif rule.pk in rule_ids:
            others = sorted(
                name
                for other_id, name in names_by_rule.items()
                if other_id != rule.pk and name is not None
            )
            drop.append(SharedRecommendation(user_id, tuple(others)))
    return RecommendationChanges(
        recommend=tuple(recommend),
        add_rule_recommendation=tuple(add_rule_recommendation),
        remove=tuple(remove),
        drop_rule_recommendation=tuple(drop),
    )


def _join_recommendations(rule: RegistrationRule, user_ids: Iterable[int]) -> None:
    """Attach the rule to rule-made recommendations it does not yet hold."""
    # Re-read under a lock: the row may have been deleted, or turned out to be
    # staff-made, since the classifying read.
    for recommendation in (
        RecommendedCourse._base_manager.select_for_update(no_key=True)
        .filter(
            site_id=rule.site_id, course_id=rule.course_id, user_id__in=list(user_ids)
        )
        .order_by("pk")
        .prefetch_related("rule_recommendations")
    ):
        held_by = {held.rule_id for held in recommendation.rule_recommendations.all()}
        if not held_by or rule.pk in held_by:
            continue
        try:
            with transaction.atomic():
                RuleRecommendation._base_manager.create(
                    site_id=rule.site_id, recommendation=recommendation, rule=rule
                )
        except IntegrityError:
            continue


def apply_recommendation_changes(
    rule: RegistrationRule, changes: RecommendationChanges
) -> EvaluationResult:
    """Write the changes, in user-pk order, with explicit site ids throughout."""
    recommended: list[int] = []
    to_join: list[int] = list(changes.add_rule_recommendation)
    recommend: list[int] = []
    if changes.recommend:
        # Re-read under the users' locks: a registration saved since the
        # classifying read takes the same lock before it reads, so it is either
        # committed and seen here, or waits and sees the recommendation made below.
        lock_users(rule.site_id, changes.recommend)
        registered = _registered_users(rule.site_id, rule.course_id, changes.recommend)
        recommend = [
            user_id for user_id in changes.recommend if user_id not in registered
        ]
    for user_id in recommend:
        try:
            # A savepoint per row: a recommendation made by someone else between
            # the read and this write hits the unique constraint, and only this
            # row rolls back. The user then joins that row if a rule made it.
            # Explicit site_id: a task has no request for the model to read it from.
            with transaction.atomic():
                recommendation = RecommendedCourse._base_manager.create(
                    site_id=rule.site_id, user_id=user_id, course_id=rule.course_id
                )
                RuleRecommendation._base_manager.create(
                    site_id=rule.site_id, recommendation=recommendation, rule=rule
                )
        except IntegrityError:
            to_join.append(user_id)
            continue
        recommended.append(user_id)
    _join_recommendations(rule, sorted(to_join))

    removed: list[int] = []
    leaving = [*changes.remove, *(d.user_id for d in changes.drop_rule_recommendation)]
    # Re-read under a lock: a clearing receiver may have deleted the row, or
    # another rule may have attached itself to it or let go of it, since the
    # classifying read.
    for recommendation in (
        RecommendedCourse._base_manager.select_for_update(no_key=True)
        .filter(site_id=rule.site_id, course_id=rule.course_id, user_id__in=leaving)
        .order_by("pk")
        .prefetch_related("rule_recommendations")
    ):
        held_by = {held.rule_id for held in recommendation.rule_recommendations.all()}
        if rule.pk not in held_by:
            continue
        if held_by == {rule.pk}:
            recommendation.delete()
            removed.append(recommendation.user_id)
        else:
            RuleRecommendation._base_manager.filter(
                recommendation=recommendation, rule=rule
            ).delete()
    return EvaluationResult(
        recommended=tuple(recommended), recommendations_removed=tuple(removed)
    )


def _set_is_active(
    registrations: QuerySet[LearnerCourseRegistration], is_active: bool
) -> list[LearnerCourseRegistration]:
    """Save the flip row by row, as the engine, and return the rows written."""
    written = list(registrations.order_by("learner_id"))
    with engine_writes():
        for registration in written:
            registration.is_active = is_active
            registration.save(update_fields=["is_active"])
    return written


def _register_scope(rule: RegistrationRule, state: RuleState) -> list[UUID]:
    """Every learner the rule matches plus every learner it owns a registration for."""
    return sorted(
        set(
            get_rule_kind(rule.kind)
            .matching_learners(state)
            .values_list("pk", flat=True)
        )
        | set(
            Learner._base_manager.filter(
                site_id=rule.site_id,
                learnercourseregistration__rule_registration__rule_id=rule.pk,
            ).values_list("pk", flat=True)
        )
    )


def _recommend_scope(rule: RegistrationRule, state: RuleState) -> list[int]:
    """Every user the rule matches plus every user it holds a RuleRecommendation for."""
    return sorted(
        set(
            get_rule_kind(rule.kind)
            .matching_learners(state)
            .values_list("user_id", flat=True)
        )
        | set(
            RecommendedCourse._base_manager.filter(
                site_id=rule.site_id, rule_recommendations__rule_id=rule.pk
            ).values_list("user_id", flat=True)
        )
    )


def _register_step(
    rule: RegistrationRule, learner_ids: list[UUID], run: RunSummaries | None
) -> EvaluationResult:
    return apply_rule_changes(
        rule,
        classify_rule_changes(rule, RuleState.from_rule(rule), learner_ids=learner_ids),
        run=run,
    )


def _recommend_step(
    rule: RegistrationRule, user_ids: list[int], run: RunSummaries | None
) -> EvaluationResult:
    """Recommendations write no audit entries, so the run is unused."""
    return apply_recommendation_changes(
        rule,
        classify_recommendation_changes(
            rule, RuleState.from_rule(rule), user_ids=user_ids
        ),
    )


def _run_in_batches[PK: (UUID, int)](
    rule_id: UUID,
    site_id: int,
    started_at: datetime,
    in_scope: Sequence[PK],
    step: Callable[[RegistrationRule, list[PK], RunSummaries | None], EvaluationResult],
    run: RunSummaries | None,
) -> EvaluationResult:
    result = EvaluationResult()
    for batch in itertools.batched(
        in_scope, config.REGISTRATION_RULE_BATCH_SIZE, strict=False
    ):
        # One transaction per batch, re-reading the rule under a row lock, so a
        # rule disabled or a switch turned off mid-run takes effect at the next
        # batch rather than after the whole organisation.
        part = run.part() if run else None
        with transaction.atomic():
            rule = (
                RegistrationRule._base_manager.select_for_update(no_key=True)
                .filter(pk=rule_id, site_id=site_id)
                .first()
            )
            if rule is None or not rules_enabled_for(rule.organisation_id):
                return result
            result = result.merged_with(step(rule, list(batch), part))
        if run and part:
            run.merge(part)
    # update(), not save(): a finished run is not an edit of the rule.
    RegistrationRule._base_manager.filter(pk=rule_id, site_id=site_id).update(
        last_evaluated_at=started_at
    )
    return result


def evaluate_rule(rule_id: UUID, site_id: int) -> EvaluationResult:
    """Reconcile one rule against everyone it matches or owns."""
    rule = RegistrationRule._base_manager.filter(pk=rule_id, site_id=site_id).first()
    if rule is None or not rules_enabled_for(rule.organisation_id):
        return EvaluationResult()
    # The run's start, not its end: an edit made while it runs is not applied
    # by it, and must still read as unapplied afterwards.
    started_at = timezone.now()
    state = RuleState.from_rule(rule)
    if rule.outcome == RegistrationRule.Outcome.RECOMMEND:
        return _run_in_batches(
            rule_id,
            site_id,
            started_at,
            _recommend_scope(rule, state),
            _recommend_step,
            None,
        )
    run = RunSummaries(rule.site)
    try:
        return _run_in_batches(
            rule_id,
            site_id,
            started_at,
            _register_scope(rule, state),
            _register_step,
            run,
        )
    finally:
        # Even when a mid-run switch stopped the batches or one raised: the
        # batches that finished committed their entries, which show on the
        # organisation's Audit log only under a summary.
        run.write(actor=None, reason=rule.name)


def evaluate_learner(learner_id: UUID, site_id: int) -> EvaluationResult:
    """Reconcile one learner against the rules that match or own them.

    Locks only the Learner row; evaluate_rule locks only the rule. Both locks
    are no-key, so the key-share lock a foreign key check takes on the other
    run's row does not wait: registering this learner under a locked rule, or
    a batch learner under this lock, goes through.
    """
    result = EvaluationResult()
    with transaction.atomic():
        learner = (
            Learner._base_manager.select_for_update(no_key=True)
            .filter(pk=learner_id, site_id=site_id)
            .first()
        )
        if learner is None:
            return result
        rules = (
            RegistrationRule._base_manager.filter(site_id=site_id)
            .filter(
                Q(organisation_id=learner.organisation_id, is_enabled=True)
                | Q(rule_registrations__registration__learner_id=learner_id)
                | Q(rule_recommendations__recommendation__user_id=learner.user_id)
            )
            .distinct()
            .order_by("pk")
        )
        for rule in switched_on(rules):
            if rule.outcome == RegistrationRule.Outcome.RECOMMEND:
                result = result.merged_with(
                    _recommend_step(rule, [learner.user_id], None)
                )
            else:
                result = result.merged_with(_register_step(rule, [learner_id], None))
    return result


def evaluate_organisation(organisation_id: UUID, site_id: int) -> EvaluationResult:
    """Every rule of the organisation, disabled ones included, so their registrations catch up."""
    result = EvaluationResult()
    for rule_id in (
        RegistrationRule._base_manager.filter(
            organisation_id=organisation_id, site_id=site_id
        )
        .order_by("pk")
        .values_list("pk", flat=True)
    ):
        result = result.merged_with(evaluate_rule(rule_id, site_id))
    return result
