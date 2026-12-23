# Google Analytics 4 and Google Ads

This file is the source of truth for GA4 and Google Ads settings on an FLS deployment. If a value is wrong, fix it here first, then on the platforms. The values assume a deployment in South Africa, South African visitors and South Africa-targeted campaigns.

Sections 1 to 5 are for whoever sets up the Google platforms. Follow them top to bottom; they list what to set, not where to click. Section 6 is for developers of a concrete project. Meta and TikTok are set up separately: [Meta and TikTok pixels](./meta-and-tiktok-pixels.md).

## What FLS sends

One gtag.js tag loads on every page except those `analytics_enabled` in `freedom_ls/deployment/context_processors.py` refuses (URLs that carry a one-time token). Page views come from GA4's enhanced measurement. Signed-in visitors carry `user_id`, their numeric account ID. No email, name or phone number is sent.

Event names are `AnalyticsEvent` in `freedom_ls/base/analytics_events.py`; the parameters each course event carries are in `freedom_ls/course_access/analytics_events.py`. `generate_lead` is for a concrete project's marketing forms; FLS never sends it.

Staff and cohort registrations happen away from the learner's browser, so they never produce `course_registered` and that funnel step undercounts. `course_started` still covers those learners.

Consent Mode is set in the tag itself and needs no configuration: see [analytics and advertising](../product/security-and-data-handling.md#analytics-and-advertising).

## Environments

| Environment | GA4 | Google Ads |
| --- | --- | --- |
| Production | Its own property, set up as below | Set up as below |
| Staging | Its own property, set up exactly as below | None. No Ads ID and no labels, or test sign-ups count as real conversions |

The measurement ID and Ads ID are set once per FLS deployment. Every site the deployment serves shares one GA4 property and one Ads account, told apart by the Hostname dimension.

## 1. GA4 property

Do this before launch. GA4 applies a custom dimension only to events that arrive after it is registered, and never backfills.

**Property.**

| Setting | Value |
| --- | --- |
| Reporting time zone | South Africa (GMT+02:00) |
| Currency | South African Rand (ZAR) |
| Reporting identity | Blended |
| Event data retention | 2 months |
| Reset user data on new activity | On |
| Google Signals | Off |
| User-provided data collection | Off |

2-month retention limits only explorations; standard reports keep their data.

**Data stream.** One Web stream for the production domain.

| Setting | Value |
| --- | --- |
| Enhanced measurement: Page views | On |
| Enhanced measurement: Page changes based on browser history events | On. Most FLS navigation changes the URL without a full page load |
| Enhanced measurement: Form interactions | Off. It fires on every form, quiz pages included |
| Enhanced measurement: Scrolls, Outbound clicks, Site search, Video engagement, File downloads | On |
| Redact data: Email | On |
| Redact data: Query parameters | Off. It only works with a list of parameters, and no FLS URL puts personal data in a query parameter |
| List unwanted referrals | Empty |

**Data filters.**

| Filter | State |
| --- | --- |
| Developer Traffic | Active |

**Custom dimensions.** Register these seven, all event-scoped. The dimension name is the parameter
name.

| Dimension / parameter name | Scope |
| --- | --- |
| `course_id` | Event |
| `course_slug` | Event |
| `access_type` | Event |
| `request_kind` | Event |
| `registration_method` | Event |
| `registration_source` | Event |
| `lead_form` | Event |

`course_id` never changes, but a renamed slug splits a course's history across two `course_slug` values. Where that history matters, use a free-form exploration with `course_id` and `course_slug` both as rows.

Leave the `method` parameter unregistered.

**Created event.** `course_access_requested` mixes interest clicks with applications. Create:

| Setting | Value |
| --- | --- |
| Custom event name | `course_application_submitted` |
| Matching condition 1 | `event_name` equals `course_access_requested` |
| Matching condition 2 | `request_kind` equals `application` |
| Copy parameters from the source event | On |

**Key events.** Mark exactly these five:

- `sign_up`
- `course_registered`
- `course_application_submitted`
- `course_completed`
- `generate_lead` (fires only once the downstream project has a lead form; mark it now anyway)

Leave `course_access_requested` unmarked: it would count every application twice and every interest click as a conversion. Leave `course_started` unmarked, as it is a funnel step.

**Funnel exploration.** Name it `Course funnel`. Open funnel, steps:

1. `sign_up`
2. `course_access_requested` OR `course_registered`
3. `course_started`
4. `course_completed`

Breakdown: `course_slug`. Funnel explorations allow one breakdown dimension, and a slug is readable where a UUID is not. A renamed course shows as two rows.

## 2. Google Ads account

Production only.

| Setting | Value |
| --- | --- |
| Time zone | South Africa (GMT+02:00), matching the GA4 property |
| Currency | South African Rand (ZAR). Set when the account is created and can't be changed afterwards |
| Auto-tagging | On |
| Enhanced conversions for web | Off |
| GA4 link | Link the production GA4 property. Import site metrics on. Personalised advertising off |

## 3. Conversions in Google Ads

A conversion reaches Ads either from an **Ads tag** conversion action that FLS fires in the browser, or from an **imported** GA4 key event. Each moment below uses exactly one route, so nothing counts twice.

Use the Ads tag wherever FLS can fire it: it reaches bidding within hours and counts view-through and engaged-view conversions, which Display, YouTube, Demand Gen and Performance Max use (Search needs neither). Applications and completions are imported because they exist as separate events only inside GA4.

| Moment | Route | Ads conversion action name | Goal category | Primary / secondary |
| --- | --- | --- | --- | --- |
| Course registration | Ads tag, fired on `course_registered` | `FLS course registration` | Sign-up | Primary |
| Application submitted | Import GA4 key event `course_application_submitted` | `FLS application submitted` | Submit lead form | Primary |
| Lead form | Ads tag, fired on `generate_lead` | `FLS lead` | Submit lead form | Primary |
| Account created | Ads tag, fired on `sign_up` | `FLS sign-up` | Sign-up | Secondary |
| Course completed | Import GA4 key event `course_completed` | `FLS course completed` | Other | Secondary |

`sign_up` is secondary because bidding on it chases accounts that never register for a course, and `course_completed` because it lags the ad click by weeks.

Do not import the GA4 key events `sign_up`, `course_registered` or `generate_lead` into Ads; the Ads tag already reports them.

**Settings for all five conversion actions:**

| Setting | Value |
| --- | --- |
| Value | Don't use a value |
| Count | One |
| Click-through conversion window | 30 days |
| Engaged-view conversion window | 3 days |
| View-through conversion window | 1 day |
| Attribution model | Data-driven |

The three Ads tag actions are Website actions set up manually with code, not from a URL rule. Each tag snippet contains `send_to: 'AW-XXXXXXXXX/LABEL'`; the part after the slash is the label. `FLS lead` shows as inactive while there is no lead form, which is expected.

## 4. Values for the deployer

Production:

| Environment variable | Value |
| --- | --- |
| `GOOGLE_ANALYTICS_MEASUREMENT_ID` | The production data stream's `G-…` ID |
| `GOOGLE_ADS_CONVERSION_ID` | The Ads account's `AW-…` ID |
| `GOOGLE_ADS_CONVERSION_LABELS` | `course_registered=<label of FLS course registration>,generate_lead=<label of FLS lead>,sign_up=<label of FLS sign-up>` |

Staging:

| Environment variable | Value |
| --- | --- |
| `GOOGLE_ANALYTICS_MEASUREMENT_ID` | The staging data stream's `G-…` ID |
| `GOOGLE_ADS_CONVERSION_ID` | Unset |
| `GOOGLE_ADS_CONVERSION_LABELS` | Unset |

If campaigns ever target a country other than South Africa, tell the deployer. Ads calls Google's domain for the visitor's country, and the Content Security Policy (`SECURE_CSP_REPORT_ONLY` in `config/settings_base.py`) lists only `www.google.co.za` among the country domains.

## 5. Checking it works

On production, with Tag Assistant connected:

1. Sign up, register for a free course, open its first page and complete it.
2. Submit an application for an application-gated course.
3. In GA4 DebugView, each event appears once with its parameters, and `user_id` appears after sign-in.
4. In Tag Assistant, `sign_up` and `course_registered` each carry a `conversion` event with the matching `send_to`.
5. Within a few hours the Ads tag conversion actions move to "Recording conversions". The two imported ones follow within about a day.

## 6. For developers of a concrete project

- **Turning it off.** Leave `freedom_ls.google_tag` out of `INSTALLED_APPS` and drop its context processor. FLS's views still record events while `freedom_ls.meta_pixel` or `freedom_ls.tiktok_pixel` is installed.
- **Lead forms.** FLS ships none. After your form validates and saves, call `record_analytics_event(request, AnalyticsEvent.GENERATE_LEAD, {"lead_form": "call_me_back"})` from `freedom_ls/base/analytics_events.py`; the next page the visitor sees sends it. It raises `ValueError` for a name or parameter GA4 would reject. Send the form's name, never anything the visitor typed. For a form about one course, add `course_event_params(course)` so its leads line up with the course funnel.
- **Landing pages** need no event: GA4 records the first page of each session. To tell marketing landing pages apart, override one block of `_base.html`:

  ```django
  {% block google_analytics %}
      {% include "partials/google_analytics.html" with content_group="landing_page" %}
  {% endblock %}
  ```

  Every event from that page, `page_view` included, then carries the predefined `content_group` dimension, which needs no GA4 setup. Link onward with ordinary full-page links: the group is set once per full page load, so a boosted navigation would carry it to later pages. See [landing pages](./landing-pages.md).
- **Pages that do not extend `_base.html`** include `partials/google_analytics.html` (and `partials/posthog.html` for PostHog) in the `<head>`, guarded by `{% if google_analytics_measurement_id %}`, and `partials/analytics_events.html` directly before `</body>`. Without the events partial, an event waits in the session and fires on the next FLS page.
- **Campaign links.** GA4 reads `utm_*` tags from the landing URL. Referral links pass the query string through, so tags on the short link reach GA4. GA4 ignores the referral code, so a referral link with no `utm_*` tags shows as direct traffic.
- **Consent banner.** FLS ships none. A project that adds one replaces the `analytics_enabled` context processor with its own, keeping the refusal of token-bearing URLs, and calls `gtag('consent', 'update', …)` when a visitor accepts.
