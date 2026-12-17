# Best practices: stopping self-service from reactivating a staff-deactivated Learner

Written from established practice and general knowledge. No pages were fetched in this run, so the URLs below are pointers to check, not verified quotes.

## 1. Soft deactivation vs self-service re-enrolment

- Treat deactivation as a staff-owned state, not a flag any path can flip. Self-service must not be able to lift an administrative suspension. Moodle's "suspended" enrolment status and Open edX's `is_active=False` enrolment both work this way. In Moodle the learner cannot re-enrol themselves over a suspension, and the data is kept.
- Keep the data on deactivation (registrations, cohorts, progress) and bring it all back only on an explicit staff reactivation. This is already the FLS behaviour, so the fix only has to close the self-service path.
- Settled in the idea: a self-service path never reactivates and never adds a registration under a deactivated Learner. This matches the usual rule that a suspension outranks any enrolment flow.
- Check the guard on the server in the action itself (`self_register`), not only by hiding UI. Direct POSTs and stale pages must hit the same refusal.
- Refs: https://docs.moodle.org/en/Enrolment_status (Moodle: suspended enrolments), https://owasp.org/www-community/Broken_Access_Control (state checks on the server).

## 2. Keep "get or create" apart from reactivation

- A `get_or_create_*` helper should do exactly that: return the existing row unchanged or create one. Changing state on an existing row is a hidden side effect. It is surprising for callers, and here it caused the bug.
- Prefer explicit, named transitions, such as `reactivate_learner(learner, actor)` and `deactivate_learner(learner, actor)`. Each one is the single place a transition happens and the single place an audit entry is written.
- Django's own `get_or_create(defaults=...)` applies `defaults` only on create and never updates an existing row. `update_or_create` is the one to avoid for this reason. Refs: https://docs.djangoproject.com/en/stable/ref/models/querysets/#get-or-create
- `get_or_create_staff_member` already follows this pattern. Make `ensure_learner` do the same, with staff callers (`add_learner`, the Reactivate action) calling an explicit reactivate step. Factories, QA seed commands and `create_demo_data` then call the plain helper and never need a hidden reactivation.
- Self-service callers need to tell "created", "existing active" and "existing deactivated" apart. Return the row and let the caller check `is_active`, or raise a specific exception such as `LearnerDeactivatedError`. Use a specific exception, not a silent no-op, to stay within the project's "no silent failures" rule.
- Do the check and the registration write in one transaction. Use `select_for_update` on the Learner if a concurrent staff deactivation could race with a registration.
- Refs: https://martinfowler.com/bliki/CommandQuerySeparation.html (a query-style helper should not mutate).

## 3. Per-tenant membership suspension

- Model the suspension on the membership (the per-organisation Learner row), not on the user account. Standard multi-tenant SaaS practice (Slack workspace deactivation, GitHub org membership removal, Auth0 per-organisation membership) is that suspension is scoped to one tenant and the identity stays valid elsewhere.
- This matches the settled answer. A learner deactivated in organisation A who is active in B can still register through B, and the Registration goes to B.
- Resolve the tenant first, then evaluate the membership in that tenant only. A course open to several organisations needs a rule for which organisation to use. Choose among the organisations where the learner is active. If there is none and at least one is deactivated, refuse. Never fall back to a deactivated row.
- Refs: https://auth0.com/docs/manage-users/organizations (per-organisation membership), https://learn.microsoft.com/en-us/azure/architecture/guide/multitenant/considerations/tenancy-models (tenant isolation).

## 4. What to show a suspended member

- Say what happened and what to do next, with no jargon and no blame. The settled copy follows this: "Your access through <organisation> is paused. Contact them to restore it."
- Do not reveal the staff reason or who deactivated them. Do not suggest they can fix it themselves.
- Return a refusal with a sensible status. Use 403 for a full page. For an HTMX action, use the project convention (422 for validation-style errors) and render the message inline where the Register button was.
- Keep the course visible, as settled, so the learner sees why they cannot join and is not left wondering where it went.
- Make the message name the organisation, which matters when the learner belongs to several.
- Refs: https://www.nngroup.com/articles/error-message-guidelines/ (Nielsen Norman Group error message guidelines).
- Remove the self-registration sentence from the deactivate dialog, as settled. If anything is said there, say that the learner stays deactivated until staff reactivate them.

## 5. Audit logging of state changes by actor

- Record who, what, when and via which path for every transition: actor (user or a named system source), the learner, the organisation, the old and new state, a timestamp and the action name.
- The current log shows a "system reactivation" for the self-register case. That is a symptom of the hidden side effect. Once only the explicit transitions change `is_active`, every reactivation has a real staff actor.
- Log refused attempts too. A "self-registration refused: deactivated" entry makes the refusal visible to staff and gives evidence for the open question about notifying them. Log it at the same place as the other audit events, and do not add general logging, since the project rule says not to.
- Write the audit entry in the same transaction as the state change so the two cannot drift apart.
- Whether to notify staff of a refused attempt is an open question. Best practice leans to recording it in the audit log (cheap, no spam) and leaving a push notification out until someone asks. This avoids building something not requested.
- Refs: https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html (OWASP logging: who, what, when), https://django-simple-history.readthedocs.io/ (history with the acting user).

## Suggested approach for the spec

1. Make `ensure_learner` never change `is_active` on an existing row, or split it: a plain get-or-create plus an explicit `reactivate_learner`.
2. `self_register` checks the target organisation's Learner. If it is deactivated, it raises a specific error that the view turns into the settled message. It adds no registration.
3. `add_learner` and the Reactivate action call the explicit reactivate step and write the audit entry with the staff actor.
4. For a course open to several organisations, pick an organisation where the learner is active. Refuse only if none is.
5. Update the deactivate dialog copy.
6. Tests: deactivated self-register is refused and writes no registration or reactivation. Staff add and Reactivate still work. A learner deactivated in A and active in B registers through B. Check that the refusal is enforced on a direct POST.

status: ok
