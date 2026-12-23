# FreedomLS API

The API under `/api/v1/` is a read-only JSON API for scripts that sync a site's data into another
system. Each app registers its endpoints in its own `api.py`, on
[`ReadOnlyApiViewSet`](../freedom_ls/api/viewsets.py).

`GET /api/v1/schema/` returns the OpenAPI 3 schema, with every field and filter. It takes any
active key, whatever its scopes. Scopes are [`ApiScope`](../freedom_ls/api/scopes.py); page sizes
and the rate limit are in [`freedom_ls/api/config.py`](../freedom_ls/api/config.py).

## Versioning

Within v1 the API only grows: new endpoints, fields, filters and scopes. Removing or renaming a
field, or changing what one means, needs `/api/v2/`. Clients ignore fields they do not know.

## Keys

- **HTTPS only.** The key travels in the `Authorization: Bearer` header on every request, and
  FreedomLS does not reject plain HTTP itself. A key sent over `http://` is compromised: revoke it
  and issue a new one.
- **One site per key.** A key works only on the host of the site whose admin issued it. Any other
  host gets a 401.
- **Issue** a key under **API keys** in the Django admin. The full key is shown once; only a
  SHA-256 hash is stored. Its prefix is a public id, shown in the admin and the audit log.
- **Rotate** to change anything but the name: issue the new key, switch the script over, check a
  run succeeds, then revoke the old one. Revoking first leaves the script with no working key.
- **Revoke** takes effect at once and is permanent. Keys are never deleted, so audit entries keep
  their target.
- The admin's "last used" time is accurate to 5 minutes (`LAST_USED_RESOLUTION` in
  [`freedom_ls/api/models.py`](../freedom_ls/api/models.py)).

The key is read from the header alone; one in the query string is ignored.

## Errors and rate limit

A bad query parameter is a 400 keyed by the parameter name. Every bad key (malformed, unknown,
revoked, expired or for another site) gets the same 401. A key without the endpoint's scope gets a
403 naming the scope, and an id that is not on the key's site is a 404. Branch on the status and
`code`, not the `detail` text.

Past the per-key rate limit the response is a 429 with `Retry-After`; wait that long. The counters
live in the `default` cache, which must be shared by every web process: with a per-process cache a
key gets the rate multiplied by the process count. Check `freedom_ls_api.W001` warns when `DEBUG`
is off.

## Syncing data

### Pages

- Rows come in ascending order of the endpoint's ordering field, then `id`. Paging is by position,
  so rows sharing an ordering value are never skipped or repeated across pages.
- Follow `next` verbatim until it is `null`. Its cursor is tied to the endpoint that issued it, and
  an edited or borrowed one is a 400.
- There is no `previous` link and no total count.

### Incremental syncs

| Endpoint | Ordering field | Filter | Recipe |
| --- | --- | --- | --- |
| `users` | `updated_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `learner-course-registrations` | `updated_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `cohort-course-registrations` | `updated_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `course-interests` | `updated_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `course-progress` | `updated_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `course-applications` | `updated_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `referral-codes` | `created_at` | none | [Full pull](#full-pull) |
| `referral-code-hits` | `hit_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `signup-attributions` | `signed_up_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `attribution-touches` | `recorded_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `conversions` | `recorded_at` | `updated_since` | [Checkpoint](#checkpoint) |
| `first-touch-counts` | `day` | `day_since` | [Lookback](#lookback) |

Every filter is inclusive. `updated_since` compares against the ordering field and needs ISO 8601
with an offset or `Z`; a naive time is a 400. An unknown query parameter is ignored, so a
misspelled filter returns every row.

A change to a synced value has to move the endpoint's ordering field. `QuerySet.update()` skips
`auto_now`, so code that uses it sets `updated_at` itself.

### Checkpoint

1. Upsert by `id`.
2. Expect repeats: a row updated while a run is paging moves to the end and comes back.
3. Take the largest filter-field value seen, minus 5 minutes, as the next `updated_since`. The
   margin covers rows that committed late with an earlier timestamp.
4. Save the checkpoint only after `next` is `null`. A failed run restarts from the old one.

The first run sends no `updated_since`. Each endpoint keeps its own checkpoint.

```python
import time
from collections.abc import Callable
from datetime import datetime, timedelta

import httpx


def sync(
    client: httpx.Client,
    url: str,
    field: str,
    since: str | None,
    upsert: Callable[[dict], None],
) -> str | None:
    """Pull every row changed since the checkpoint. Return the next checkpoint."""
    params = {"updated_since": since} if since else {}
    next_url: str | None = str(httpx.URL(url, params=params))
    newest: datetime | None = None
    while next_url:
        response = client.get(next_url)
        if response.status_code == 429:
            time.sleep(int(response.headers.get("Retry-After", "1")))
            continue
        response.raise_for_status()
        page = response.json()
        for row in page["results"]:
            upsert(row)  # keyed on row["id"]
            seen = datetime.fromisoformat(row[field])
            newest = seen if newest is None or seen > newest else newest
        next_url = page["next"]  # follow verbatim
    if newest is None:
        return since
    return (newest - timedelta(minutes=5)).isoformat()
```

### Full pull

Referral codes have no filter, and they change in place with nothing to timestamp the change. Every
run reads every page.

### Lookback

A first-touch count rises through its `day` with no timestamp, and only today's row is incremented.
Each run asks `day_since` yesterday and upserts by `id`; after a missed run, ask from the day of the
last successful one. `day_since` is `YYYY-MM-DD`. `day` is a date in the project's `TIME_ZONE`, so
work out "yesterday" there. A missing row means zero.

### Deletions

No endpoint reports a deleted row; it stops appearing. Deactivation is visible as
`is_active: false`. Users and learners are erased by
[force delete](../freedom_ls/learner_progress/force_delete.py). The development commands
`danger_content_delete` and `danger_clear_all_course_progress` also remove rows.

| Endpoint | Rows disappear when |
| --- | --- |
| `users` | The user is force deleted. |
| `learner-course-registrations` | The user or the learner is force deleted, or by `danger_content_delete`. |
| `cohort-course-registrations` | Only by `danger_content_delete`. |
| `course-interests` | The user removes their interest, or the user or course is deleted. |
| `course-progress` | The user or learner is force deleted, or by either `danger_` command. |
| `course-applications` | The user is force deleted, an unclaimed anonymous applicant is erased, a claim discards a duplicate application, or by either `danger_` command. |
| `referral-codes` | Never. |
| `referral-code-hits` | Housekeeping prunes hits past `REFERRAL_TRACKING_HIT_RETENTION_DAYS`. |
| `signup-attributions` | The user is deleted. |
| `attribution-touches` | The user is deleted, or housekeeping prunes a touch past `REFERRAL_TRACKING_TOUCH_RETENTION_DAYS` that no conversion points at. |
| `conversions` | The user is deleted, or a claim discards a draft application (the claimed application records its own). |
| `first-touch-counts` | Never. |

Retention settings are in
[`freedom_ls/referral_tracking/config.py`](../freedom_ls/referral_tracking/config.py). To catch
deletions, run a periodic full pull and, once `next` is `null`, remove the ids it did not return.
Keeping pruned hits is the client's choice; a deleted user's data is the client's to delete.

## Copied names

Registration, interest and progress rows copy names from other records: the user's email and name,
and the organisation, cohort and course titles. Changing those does not move the row's
`updated_at`. For current identity, join `user_id` to `users`; for current titles, run a periodic
full pull. Course applications differ on identity: an applicant's email or name is part of the
application, so changing it moves `updated_at`.

## Users

`/api/v1/users/`:
[`UserApiSerializer` and `UserApiViewSet`](../freedom_ls/accounts/api.py).

- Passwords, superuser status, groups and permissions are never returned.
- Saving the user, or saving or deleting one of their email addresses, moves `updated_at`.
- `last_login` and `last_active` do not move it, so only a full pull has their current values. Each
  is `null` when never recorded. `last_active` is written at most once per
  `LAST_ACTIVE_WRITE_SECONDS` ([`freedom_ls/accounts/config.py`](../freedom_ls/accounts/config.py)).

## Learner course registrations

`/api/v1/learner-course-registrations/`:
[`LearnerCourseRegistrationApiSerializer`](../freedom_ls/learner_management/api.py) and its
viewset.

- Inactive registrations are returned, and there is no `is_active` filter. Any change to the
  registration moves `updated_at`.
- `self_registered` is `false` for registrations by staff, import or registration rule, and for
  those made before FreedomLS recorded who registered.
- `is_active: true` does not mean the user can open the course: a learner deactivated in their
  organisation keeps active registrations.
- A restart keeps the old registration, sets its `superseded_at`, and adds a row linked back by one
  of the `previous_*` ids. See `restart_course` in
  [`learner_actions.py`](../freedom_ls/learner_management/learner_actions.py).
- Rows are registrations, not people: one per course, organisation and restart. Cohort members
  reach a course through the cohort's registration. To count people, count distinct `user_id`.
- On rows older than the `updated_at` column, it starts as `registered_at`.

## Cohort course registrations

`/api/v1/cohort-course-registrations/`:
[`CohortCourseRegistrationApiSerializer`](../freedom_ls/learner_management/api.py) and its viewset.

- A row does not say who is in the cohort; the API lists no cohort members.
- Inactive registrations are returned, with no `is_active` filter. Restarting one member leaves the
  cohort's row unchanged.
- `is_active: true` under a deactivated cohort grants no access.
- On rows older than the `updated_at` column, it starts as `registered_at`.

## Course interest

`/api/v1/course-interests/`:
[`CourseInterestApiSerializer` and its viewset](../freedom_ls/course_interest/api.py).

- A user has at most one row per course. Removing interest deletes it, and showing interest again
  creates a new `id`, so a client holds both until a full pull removes the old one.
- On rows older than the `updated_at` column, it starts as `created_at`.

## Course progress

`/api/v1/course-progress/`:
[`CourseProgressApiSerializer` and its viewset](../freedom_ls/learner_progress/api.py).

- One row per learner per registration, so a person can have several for one course (direct and
  cohort, two organisations, restarts). Count distinct `user_id` per `course_id`.
- `registration_kind` says which registration endpoint `registration_id` points into.
- Rows under a deactivated registration or a deactivated learner are returned, and the row has no
  `is_active`. Join to the registration to read its state.
- `is_current_run: false` marks a run a restart closed. Its `progress_percentage` stays where it
  ended when course content changes.
- `progress_percentage` is the stored value the learner sees. The receivers in
  [`signals.py`](../freedom_ls/learner_progress/signals.py) and the
  `recalculate_progress_percentages` command rewrite it.
- `started_at` is `null` until the learner opens the course, `completed_time` until they complete
  it. `last_accessed_time` is their last visit and is not the sync key.
- `updated_at` moves on every change to the row: a visit, completion, a recalculation that changes
  the percentage, a cohort move, and a restart closing the run.
- On rows older than the `updated_at` column, it starts as the latest of their other timestamps.

## Course applications

`/api/v1/course-applications/`:
[`CourseApplicationApiSerializer` and its viewset](../freedom_ls/course_applications/api.py).

- **Drafts are included** (`is_submitted: false`), and there is no server-side filter for them.
- `is_submitted` and `submitted_time` stay set after a decision. On applications older than the
  stored submission time, it was backfilled from `created_at` (no form) or the form's completion.
- `decided_at` is `null` unless approved or rejected, and `withdrawn_at` unless withdrawn.
  `organisation_id` is the reviewing organisation and is always set.
- A signed-in applicant's email and name come from their account. An anonymous applicant's are
  what they typed: unverified, with `is_email_verified: false`, until they follow the claim link.
  Consent evidence and claim state are never returned.

### Answers

- One entry per answered question, in form order. Unanswered questions have no entry, and neither
  do questions the applicant's path through the form never reached.
- Key on `question_id`, not the text. `question_text`, `question_type` and option texts are those of
  the question version the applicant answered.
- `value` follows `answer_value` in
  [`form_engine/exports.py`](../freedom_ls/form_engine/exports.py): an array for checkboxes, a
  string otherwise (numbers and ISO 8601 dates included), and `null`, never `""` or `[]`, when the
  answer is empty. A file upload gives the original filename only, never the file, its path or a
  link.

### What moves `updated_at`

Saving, clearing or uploading an answer, moving to another form page, submitting, deciding or
withdrawing, a change to an anonymous applicant's details, a claim, and a signed-in applicant
changing their name or email. Signing in, changing password and sending the claim email do not.
Editing the course or form does not either, so `course_title` goes stale until a full pull.

## Referral data

All of these need the `referral_data` scope. Serializers, viewsets and filters are in
[`freedom_ls/referral_tracking/api.py`](../freedom_ls/referral_tracking/api.py). Blank text is `""`,
never `null`.

`referral_code` means two things. On hits it is the `id` of a referral code. On signup
attributions, touches, conversions and counts it is the code text from the visitor's link, which
may match no code.

### Referral codes

`/api/v1/referral-codes/`. A `code` is unique on the site ignoring case and never changes. A
retired code is deactivated, never deleted, so its text is not reused. An empty
`inactive_destination` means the site default (`REFERRAL_TRACKING_INACTIVE_DESTINATION`), and
`last_hit_at` is `null` for a code never hit.

### Referral code hits

`/api/v1/referral-code-hits/`. A hit never changes once written. `door` says whether `/go/<code>`
or `/d/<CODE>` was followed, and `is_machine_fetch` marks link previews, mail scanners and
crawlers.

### Signup attributions

`/api/v1/signup-attributions/`: one row per user, written once at signup.

- `landing_path`, `referer` and `raw_query` are stored as the browser sent them and can carry
  personal data or tokens. Treat them like the email address.
- IP address, user agent and the Google and Meta cookie ids are never returned.
- `user_email` is the current address, but changing it does not bring the row back.

### Attribution touches

`/api/v1/attribution-touches/`: one row per tracked landing by a known user, never changed.

- `occurred_at` is the landing and `recorded_at` the write, possibly days apart. Checkpoint on
  `recorded_at`; order a timeline by `occurred_at`.
- `recorded_via` is `live` (the user was signed in), `signup_flush` or `login_flush` (written later
  from the attribution cookie). `landing_path` may be empty on a flushed touch.
- Holds no IP address, user agent, referer, raw query, click ids or cookie ids.
- The `referral_code` filter ignores case.

### Conversions

`/api/v1/conversions/`: a signup, application, course interest or course registration, with the
codes in play. A row is final.

- `occurred_at` and `recorded_at` work as on touches.
- `first_touch` and `last_touch` are the earliest and latest touches within `window_days`, the
  window when resolved. With one touch they match; with none both are `null` and both codes `""`,
  which is a recorded answer. The API picks no credit model.
- The `referral_code` filter matches the first or the last code, so its count gives neither
  first-touch nor last-touch credit. Use `first_referral_code` or `last_referral_code`. All three
  ignore case.
- `target_label` is the course title (or `Account signup`) copied when recorded; it does not follow
  a rename. The target itself is not returned.

### First-touch counts

`/api/v1/first-touch-counts/`: a daily count of first landings per attribution key (`advert_code`,
`referral_code` and the five `utm_*` values), one row per `day` and `key_hash`. It holds no
personal data.

## Known data caveats

- `hit_count` and the hit log do not reconcile. `hit_count` excludes machine fetches and never goes
  down; the log keeps them and is pruned. For human visits, count hits with
  `is_machine_fetch: false` over a period the log still covers.
- One client address gets at most `REFERRAL_TRACKING_HIT_LOG_LIMIT` hits on one code per window.
  Hits past it are neither logged nor counted, so a crowd behind one Wi-Fi is undercounted.
- Past `REFERRAL_TRACKING_FIRST_TOUCH_KEY_CAP` keys on a site in one day, new keys go into the
  `is_overflow` row, which carries no campaign, so per-campaign sums are lower bounds. A campaign
  can also span two rows on the day its key values changed.
- `count` counts new attribution cookies, not visitors. Bots inflate it and nothing checks for
  made-up query strings, so compare campaigns rather than reading it as an absolute.
- The API returns no IP address, user agent or cookie ids, so it cannot feed a Google or Meta
  conversion upload.
