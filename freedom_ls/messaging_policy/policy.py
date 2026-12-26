"""The default messaging policy."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from operator import itemgetter
from typing import TYPE_CHECKING, NamedTuple

from django.db.models import BooleanField, ExpressionWrapper, F, Q, Value
from django.utils.translation import gettext as _

from freedom_ls.accounts.models import User
from freedom_ls.comms.messaging_policy import (
    MessagingDecision,
    MessagingPolicy,
    MessagingRefusal,
    RecipientGroup,
)
from freedom_ls.learner_management.capabilities import roles_granting
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_management.queries import (
    VIEW_LEARNER,
    all_cohorts_visible_to,
    can_view_any_learner,
    cohorts_visible_to,
    colleagues_of,
    educators_of,
    holds_registration_for_any_expression,
    peers_through,
    registrations_of,
    visible_learners_expression,
)
from freedom_ls.messaging_policy.chains import (
    learner_layers,
    owner_layer_expressions,
)
from freedom_ls.messaging_policy.config import config
from freedom_ls.messaging_policy.models import (
    MessagingFlag,
    OrganisationMessagingConfig,
    SiteMessagingConfig,
    is_role_list,
    organisation_controllable_roles,
)
from freedom_ls.messaging_policy.resolver import (
    resolve_flag,
    resolved_flag_expression,
)
from freedom_ls.organisations.models import Organisation
from freedom_ls.role_based_permissions.loader import get_role_config

if TYPE_CHECKING:
    from uuid import UUID

    from django.contrib.sites.models import Site
    from django.db.models import Model, QuerySet

    from freedom_ls.comms.models import Conversation


def offered_roles_for(
    site: Site,
    site_config: SiteMessagingConfig | None,
    organisation_config: OrganisationMessagingConfig | None = None,
) -> frozenset[str]:
    """The role keys a learner may be offered as educators on this site.

    The setting applies until the site row sets its own list (an empty list offers
    nobody). An organisation row that sets a list replaces it for the
    organisation-controllable roles and leaves the site-wide ones alone. Always
    intersected with the roles that grant VIEW_LEARNER, so every offered educator
    is an educator of the learner; a key the site's role config does not know is
    dropped here and reported by the system check instead, as is a stored value
    that is not a list at all.
    """
    chosen: list[str] = config.MESSAGING_OFFERED_EDUCATOR_ROLES
    if site_config is not None and site_config.offered_educator_roles is not None:
        stored = site_config.offered_educator_roles
        chosen = stored if is_role_list(stored) else []
    offered = frozenset(chosen) & roles_granting(VIEW_LEARNER, site)
    if (
        organisation_config is None
        or organisation_config.offered_educator_roles is None
    ):
        return offered
    stored = organisation_config.offered_educator_roles
    controllable = organisation_controllable_roles(site)
    own = frozenset(stored if is_role_list(stored) else []) & controllable
    return (offered - controllable) | own


def organisation_config_of(row: Learner) -> OrganisationMessagingConfig | None:
    """The messaging row of a learner row's organisation, if it has one. The
    policy loads rows with select_related, so this reads no query."""
    try:
        return row.organisation.messaging_config
    except OrganisationMessagingConfig.DoesNotExist:
        return None


def _active_members(site: Site, cohorts: QuerySet[Cohort]) -> QuerySet[Learner]:
    """The active learner rows on the site that are members of any of `cohorts`,
    once per membership."""
    return Learner.objects.filter(
        site=site, is_active=True, cohortmembership__cohort__in=cohorts
    )


class _Resolution(NamedTuple):
    """What one call needs about the sender, read once."""

    site: Site
    rows: list[Learner]  # the sender's active Learner rows on the site
    site_config: SiteMessagingConfig | None = None  # the site's override row, if any


class LayeredMessagingPolicy(MessagingPolicy):
    def can_start(
        self, *, sender: User, recipient: User, site: Site
    ) -> MessagingDecision:
        if sender == recipient:
            return MessagingDecision.refuse(MessagingRefusal.SAME_USER)
        if not (sender.is_active and recipient.is_active):
            return MessagingDecision.refuse(MessagingRefusal.INACTIVE_USER)
        resolution = self._resolve(sender, site)
        # One query answers both questions: the row is there when some candidate
        # reaches the recipient whatever it resolves to, which is what separates
        # "closed" from "no relationship", and is_open says whether one resolved open.
        by_role = self._role_condition(sender, site)
        reaches_open = by_role | self._candidate_condition(resolution, open_only=True)
        reaches_any = by_role | self._candidate_condition(resolution, open_only=False)
        is_open = (
            self._users_on_site(sender, site)
            .filter(pk=recipient.pk)
            .filter(reaches_any)
            .annotate(
                is_open=ExpressionWrapper(reaches_open, output_field=BooleanField())
            )
            .values_list("is_open", flat=True)
            .first()
        )
        if is_open is None:
            return MessagingDecision.refuse(MessagingRefusal.NO_RELATIONSHIP)
        if is_open:
            return MessagingDecision.allow()
        return MessagingDecision.refuse(MessagingRefusal.CLOSED_BY_CONFIGURATION)

    def can_reply(
        self, *, sender: User, recipient: User, site: Site, conversation: Conversation
    ) -> MessagingDecision:
        # Reply rights are symmetric: whichever direction may start now keeps the
        # conversation open, so the conversation itself is not consulted.
        forward = self.can_start(sender=sender, recipient=recipient, site=site)
        if forward.allowed:
            return forward
        backward = self.can_start(sender=recipient, recipient=sender, site=site)
        return MessagingDecision.allow() if backward.allowed else forward

    def can_reply_many(
        self,
        *,
        sender: User,
        pairs: Sequence[tuple[Conversation, User]],
        site: Site,
    ) -> dict[UUID, MessagingDecision]:
        """``can_reply`` for every pair in a number of queries that does not depend
        on how many pairs there are.

        The sender is resolved once and the forward direction is answered by one
        query over all recipients. Recipients it refused for want of an open
        route get the backward direction as well: one query for the educator and
        colleague routes, one for their learner rows, and one reading a column
        per recipient that has rows.
        """
        recipients = {recipient.pk: recipient for _, recipient in pairs}
        forward = self._start_many(sender, list(recipients.values()), site)
        reversible = [
            recipients[pk]
            for pk, decision in forward.items()
            if not decision.allowed
            and decision.reason
            in (
                MessagingRefusal.NO_RELATIONSHIP,
                MessagingRefusal.CLOSED_BY_CONFIGURATION,
            )
        ]
        backward = self._start_many_towards(sender, reversible, site)
        answers = {
            pk: MessagingDecision.allow() if pk in backward else decision
            for pk, decision in forward.items()
        }
        return {
            conversation.pk: answers[recipient.pk] for conversation, recipient in pairs
        }

    def _start_many(
        self, sender: User, recipients: list[User], site: Site
    ) -> dict[int, MessagingDecision]:
        """``can_start`` from ``sender`` to each recipient, keyed by recipient pk."""
        decisions: dict[int, MessagingDecision] = {}
        reachable: list[User] = []
        for recipient in recipients:
            if sender == recipient:
                decisions[recipient.pk] = MessagingDecision.refuse(
                    MessagingRefusal.SAME_USER
                )
            elif not (sender.is_active and recipient.is_active):
                decisions[recipient.pk] = MessagingDecision.refuse(
                    MessagingRefusal.INACTIVE_USER
                )
            else:
                reachable.append(recipient)
        if not reachable:
            return decisions
        resolution = self._resolve(sender, site)
        by_role = self._role_condition(sender, site)
        reaches_open = by_role | self._candidate_condition(resolution, open_only=True)
        reaches_any = by_role | self._candidate_condition(resolution, open_only=False)
        open_by_pk = dict(
            self._users_on_site(sender, site)
            .filter(pk__in=[recipient.pk for recipient in reachable])
            .filter(reaches_any)
            .annotate(
                is_open=ExpressionWrapper(reaches_open, output_field=BooleanField())
            )
            .values_list("pk", "is_open")
        )
        for recipient in reachable:
            is_open = open_by_pk.get(recipient.pk)
            if is_open is None:
                decisions[recipient.pk] = MessagingDecision.refuse(
                    MessagingRefusal.NO_RELATIONSHIP
                )
            elif is_open:
                decisions[recipient.pk] = MessagingDecision.allow()
            else:
                decisions[recipient.pk] = MessagingDecision.refuse(
                    MessagingRefusal.CLOSED_BY_CONFIGURATION
                )
        return decisions

    def _start_many_towards(
        self, target: User, starters: list[User], site: Site
    ) -> set[int]:
        """The pks among ``starters`` who may start a conversation with ``target``.

        Each starter's route to ``target`` is the one ``can_start`` would build
        with the starter as sender. The educator and colleague routes are read
        from the target's side (the target's learner rows and colleagues), which
        needs no per-starter grant lookup; the rest are per starter, as columns
        of one query over the target.
        """
        if not starters or not target.is_active or target.site_id != site.pk:
            return set()
        target_resolution = self._resolve(target, site)
        via_role = Q(pk__in=colleagues_of(target, site).values("pk"))
        for row in target_resolution.rows:
            via_role |= Q(pk__in=educators_of(row).values("pk"))
        starter_pks = [starter.pk for starter in starters]
        allowed = set(
            self._users_on_site(target, site)
            .filter(pk__in=starter_pks)
            .filter(via_role)
            .values_list("pk", flat=True)
        )
        remaining = [pk for pk in starter_pks if pk not in allowed]
        rows_by_user: dict[int, list[Learner]] = {}
        starter_rows = Learner.objects.filter(
            user_id__in=remaining, site=site, is_active=True
        ).select_related("messaging_config", "organisation__messaging_config", "site")
        for row in starter_rows:
            rows_by_user.setdefault(row.user_id, []).append(row)
        columns = {
            f"starter_{pk}": ExpressionWrapper(
                self._candidate_condition(
                    _Resolution(site, rows, target_resolution.site_config),
                    open_only=True,
                ),
                output_field=BooleanField(),
            )
            for pk, rows in rows_by_user.items()
        }
        if columns:
            answer = (
                User.objects.filter(pk=target.pk, site=site, is_active=True)
                .annotate(**columns)
                .values(*columns)
                .first()
            )
            allowed.update(
                pk for pk in rows_by_user if answer and answer[f"starter_{pk}"]
            )
        return allowed

    def recipients_for(self, *, sender: User, site: Site) -> QuerySet[User]:
        if not sender.is_active:
            # can_start refuses every pair for an inactive sender.
            return User.objects.none()
        return self._related_users(sender, self._resolve(sender, site), open_only=True)

    def group_recipients(
        self,
        *,
        sender: User,
        site: Site,
        recipients: Sequence[User],
        scope: Model | None = None,
        term: str = "",
    ) -> list[RecipientGroup]:
        """Group ``recipients`` by the context that connects them to the sender.

        A person is listed once, under the first group that claims them, in this
        order: the cohorts the sender can see whose name contains a word of
        ``term``, offered educator roles, the sender's courses, the other cohorts
        the sender can see, colleagues, then anyone left over. Each role, course and
        catch-all group is one query over the recipients' ids, and the cohort
        groups share one, so the query count follows neither the number of
        people nor the number of cohorts.
        """
        ids = [user.pk for user in recipients]
        groups: list[RecipientGroup] = []
        placed: set[int] = set()

        def place_ids(label: str, claimed: set[int]) -> None:
            # A person is listed once, under the first group that claims them.
            found = [
                user
                for user in recipients
                if user.pk in claimed and user.pk not in placed
            ]
            if not found:
                return
            placed.update(user.pk for user in found)
            groups.append(RecipientGroup(label=label, users=found))

        def place(label: str, members: QuerySet[User]) -> None:
            place_ids(
                label,
                set(
                    members.filter(pk__in=ids)
                    .exclude(pk__in=placed)
                    .values_list("pk", flat=True)
                ),
            )

        cohort_members = self._cohort_members(sender, site, ids, scope)
        words = term.casefold().split()
        for cohort_name, member_ids in cohort_members:
            if any(word in cohort_name.casefold() for word in words):
                place_ids(cohort_name, member_ids)
        resolution = self._resolve(sender, site)
        if resolution.rows:
            # A learner looks for their educators first, so those groups come
            # before peers.
            roles = get_role_config(site.name)
            offered_by_row = [
                (
                    row,
                    offered_roles_for(
                        site, resolution.site_config, organisation_config_of(row)
                    ),
                )
                for row in resolution.rows
            ]
            offered_anywhere = frozenset().union(
                *(offered for _, offered in offered_by_row)
            )
            for role_key in sorted(offered_anywhere):
                holders = Q()
                for row, offered in offered_by_row:
                    if role_key not in offered:
                        continue
                    holders |= Q(
                        pk__in=educators_of(row, roles=frozenset({role_key})).values(
                            "pk"
                        )
                    )
                place(
                    roles[role_key].display_name,
                    User.objects.filter(site=site).filter(holders),
                )
            for course_title, course_ids in self._courses_of(resolution.rows):
                holders_of_course = Learner.objects.filter(
                    site=site, is_active=True
                ).filter(holds_registration_for_any_expression(site, course_ids))
                place(
                    course_title,
                    User.objects.filter(pk__in=holders_of_course.values("user_id")),
                )
        for cohort_name, member_ids in cohort_members:
            place_ids(cohort_name, member_ids)
        place(_("Colleagues"), colleagues_of(sender, site))
        # Anyone the policy offers but no group above claimed still appears.
        place(_("Others"), User.objects.filter(site=site))
        return groups

    def _cohort_members(
        self, sender: User, site: Site, ids: list[int], scope: Model | None
    ) -> list[tuple[str, set[int]]]:
        """Each cohort the sender can see that holds any of `ids`, as its name and
        those members, in name order. One query."""
        cohorts = (
            cohorts_visible_to(sender, scope)
            if isinstance(scope, Organisation)
            else all_cohorts_visible_to(sender)
        )
        memberships = (
            _active_members(site, cohorts)
            .filter(user_id__in=ids)
            .order_by("cohortmembership__cohort__name", "cohortmembership__cohort_id")
            .values_list(
                "cohortmembership__cohort_id",
                "cohortmembership__cohort__name",
                "user_id",
            )
        )
        cohort_members: dict[UUID, tuple[str, set[int]]] = {}
        for cohort_id, cohort_name, user_id in memberships:
            cohort_members.setdefault(cohort_id, (cohort_name, set()))[1].add(user_id)
        return list(cohort_members.values())

    def is_messaging_staff(self, *, user: User, site: Site) -> bool:
        return can_view_any_learner(user, site)

    def email_condition(self, *, sender: User, site: Site) -> Q:
        # Being offered as a recipient is not enough: a sender with a role in
        # one organisation may know the person only as a fellow learner.
        if sender.is_superuser:
            return Q()
        return self._role_condition(sender, site)

    def cohort_condition(self, *, sender: User, site: Site, word: str) -> Q:
        cohorts = all_cohorts_visible_to(sender).filter(name__icontains=word)
        return Q(pk__in=_active_members(site, cohorts).values("user_id"))

    def visible_cohort_names(
        self, *, viewer: User, other: User, site: Site
    ) -> list[str]:
        cohorts = all_cohorts_visible_to(viewer)
        memberships = _active_members(site, cohorts).filter(user=other)
        return list(
            cohorts.filter(pk__in=memberships.values("cohortmembership__cohort_id"))
            .order_by("name", "pk")
            .values_list("name", flat=True)
        )

    def _courses_of(self, rows: list[Learner]) -> list[tuple[str, QuerySet]]:
        """Each course any of the sender's rows is registered for, by title, as
        its title and a values("course_id") queryset naming just that course.

        The queryset comes from the sender's own registration, so it matches
        whichever registration path (individual or through a cohort) put the
        sender on the course.
        """
        courses: dict[UUID, tuple[str, QuerySet]] = {}
        for row in rows:
            for registrations in registrations_of(row):
                for registration in registrations.select_related("course"):
                    courses.setdefault(
                        registration.course_id,
                        (
                            registration.course.title,
                            registrations.filter(
                                course_id=registration.course_id
                            ).values("course_id"),
                        ),
                    )
        return sorted(courses.values(), key=itemgetter(0))

    def _resolve(self, sender: User, site: Site) -> _Resolution:
        rows = list(
            Learner.objects.filter(
                user=sender, site=site, is_active=True
            ).select_related(
                "messaging_config", "organisation__messaging_config", "site"
            )
        )
        site_config = SiteMessagingConfig.objects.filter(site=site).first()
        return _Resolution(site=site, rows=rows, site_config=site_config)

    def _related_users(
        self, sender: User, resolution: _Resolution, *, open_only: bool
    ) -> QuerySet[User]:
        """With open_only, the users the sender may start with: colleagues, learners
        the sender is an educator of, and users reached through a candidate that
        resolves open. Without it, every user any candidate reaches whatever it
        resolves to.

        Built as one queryset of pk__in subqueries so it needs no distinct() and
        stays filterable.
        """
        return self._users_on_site(sender, resolution.site).filter(
            self._role_condition(sender, resolution.site)
            | self._candidate_condition(resolution, open_only=open_only)
        )

    def _users_on_site(self, sender: User, site: Site) -> QuerySet[User]:
        return User.objects.filter(site=site, is_active=True).exclude(pk=sender.pk)

    def _role_condition(self, sender: User, site: Site) -> Q:
        """Q over User rows: colleagues of the sender and the users of learners the
        sender is an educator of. Reads the sender's site grants once, so callers
        that need it twice build it once."""
        roles = roles_granting(VIEW_LEARNER, site)
        visible_learners = Learner.objects.filter(site=site, is_active=True).filter(
            visible_learners_expression(sender, roles, site)
        )
        return Q(pk__in=visible_learners.values("user_id")) | Q(
            pk__in=colleagues_of(sender, site).values("pk")
        )

    def _candidate_condition(self, resolution: _Resolution, *, open_only: bool) -> Q:
        """Q over User rows: everyone any of the sender's rows reaches through a
        candidate. A sender with no rows gets an empty Q, which adds nothing when
        OR'd with the role condition."""
        condition = Q()
        for row in resolution.rows:
            condition |= self._candidate_users_expression(
                row, resolution, open_only=open_only
            )
        return condition

    def _candidate_users_expression(
        self, row: Learner, resolution: _Resolution, *, open_only: bool
    ) -> Q:
        """One Q over User rows for every candidate this sender row produces."""
        site = resolution.site
        cohorts = self._resolved_cohorts(
            row, resolution, "learner_to_cohort_peer", open_only=open_only
        )
        own, through_cohorts = self._resolved_registrations(
            row, resolution, open_only=open_only
        )
        peers = peers_through(
            row,
            cohorts=cohorts.values("pk"),
            own_courses=own.values("course_id"),
            cohort_courses=through_cohorts.values("course_id"),
        )
        if open_only:
            layers = learner_layers(row, resolution.site_config, "learner_to_educator")
            educators = educators_of(
                row,
                roles=offered_roles_for(
                    site, resolution.site_config, organisation_config_of(row)
                ),
                through_cohorts=self._resolved_cohorts(
                    row, resolution, "learner_to_educator", open_only=True
                ).values("pk"),
                # Organisation and site role links have no cohort layer, so their chain is a constant.
                through_organisation_and_site=resolve_flag(layers).value
                == MessagingFlag.OPEN,
            )
        else:
            educators = educators_of(row)
        return Q(pk__in=peers.values("user_id")) | Q(pk__in=educators.values("pk"))

    def _resolved_cohorts(
        self, row: Learner, resolution: _Resolution, flag: str, *, open_only: bool
    ) -> QuerySet[Cohort]:
        """The cohorts the sender row is a member of, each resolved for `flag` through
        its own chain; with open_only, only those resolving open."""
        cohorts = Cohort.objects.filter(
            site=resolution.site, cohortmembership__learner=row
        )
        return self._keep_open(
            cohorts,
            row,
            resolution,
            flag,
            owner_layer_expressions("cohort", flag),
            open_only=open_only,
        )

    def _resolved_registrations(
        self, row: Learner, resolution: _Resolution, *, open_only: bool
    ) -> tuple[QuerySet[LearnerCourseRegistration], QuerySet[CohortCourseRegistration]]:
        """The sender row's active registrations by each path, each resolved for the
        course-peer flag through its own chain; with open_only, only those resolving
        open. Callers take values("course_id") of each."""
        own, through_cohorts = registrations_of(row)
        flag = "learner_to_course_peer"
        return (
            self._keep_open(
                own,
                row,
                resolution,
                flag,
                owner_layer_expressions("registration", flag),
                open_only=open_only,
            ),
            self._keep_open(
                through_cohorts,
                row,
                resolution,
                flag,
                owner_layer_expressions("cohort_registration", flag),
                open_only=open_only,
            ),
        )

    def _keep_open[T: Model](
        self,
        candidates: QuerySet[T],
        row: Learner,
        resolution: _Resolution,
        flag: str,
        candidate_layers: Mapping[str, F],
        *,
        open_only: bool,
    ) -> QuerySet[T]:
        """`candidates` unchanged, or with open_only only those whose chain resolves
        open for `flag`. `candidate_layers` are the layers a join from each candidate
        supplies."""
        if not open_only:
            return candidates
        expression = resolved_flag_expression(
            {**learner_layers(row, resolution.site_config, flag), **candidate_layers}
        )
        if isinstance(expression, Value):
            # The chain is a constant for every candidate, so no join is needed.
            return (
                candidates
                if expression.value == MessagingFlag.OPEN
                else candidates.none()
            )
        open_candidates: QuerySet[T] = candidates.annotate(resolved=expression).filter(
            resolved=MessagingFlag.OPEN
        )
        return open_candidates
