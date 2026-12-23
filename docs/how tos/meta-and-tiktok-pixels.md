# Meta and TikTok pixels

Each pixel is switched on separately. GA4 and Google Ads are set up in [Google Analytics 4 and Google Ads](./google-analytics-and-ads.md).

## What FLS sends

Each pixel loads once per page and tracks boosted and `hx-push-url` navigation through its own history listener. No email, name, phone number or `user_id` is sent to either platform; see [analytics and advertising](../product/security-and-data-handling.md#analytics-and-advertising).

An analytics event reaches a platform only when that platform's `MAPPING` names it (`freedom_ls/meta_pixel/events.py`, `freedom_ls/tiktok_pixel/events.py`). Every other event, including an interest registration, `course_started` and any name a concrete project records, sends nothing. A mapped call carries the same parameters GA4 gets.

## Conditions for setting a pixel ID

Set `META_PIXEL_ID` or `TIKTOK_PIXEL_ID` only once all three hold:

- The learner population is adults only. Both platforms' Business Tools terms forbid sending data about children.
- The privacy policy names the platform. `legal_docs/_default/privacy.md` names Meta and TikTok; a project with its own policy does the same before either ID is set.
- `VISITOR_COUNTRY_HEADER` is set, and a fronting proxy overwrites the header it names on every request, or a visitor could fake a country and defeat the gate. Without the header, neither pixel loads for anyone.

## Environments

| Environment | `META_PIXEL_ID` | `TIKTOK_PIXEL_ID` |
| --- | --- | --- |
| Production | Set | Set |
| Staging | Unset | Unset |

An unset ID keeps staging's test traffic out of both platforms' event counts and match rates.

## 1. Meta Events Manager

| Setting | Value |
| --- | --- |
| Automatic Advanced Matching | Off |

Automatic Advanced Matching scans the page's own forms for emails and phone numbers regardless of what FLS sends, so it stays off.

`CompleteRegistration`, `SubmitApplication` and `Lead` are Meta standard events and need no setup to be conversion goals. `SignUp` and `CourseCompleted` go through `fbq('trackCustom', ...)`, so build a **custom conversion** for each in Events Manager before it can be a goal.

| Conversion | Goal category | Primary / secondary |
| --- | --- | --- |
| `CompleteRegistration` (`course_registered`) | Sign-up | Primary |
| `SubmitApplication` (`course_access_requested`, application) | Submit lead form | Primary |
| `Lead` (`generate_lead`) | Submit lead form | Primary |
| `SignUp` custom conversion (`sign_up`) | Sign-up | Secondary |
| `CourseCompleted` custom conversion (`course_completed`) | Other | Secondary |

`sign_up` and `course_completed` are secondary for the reasons in the Google guide's conversions section.

## 2. TikTok Events Manager

| Setting | Value |
| --- | --- |
| Automatic Advanced Matching | Off, for the same reason as Meta's |

`CompleteRegistration`, `SubmitApplication` and `SubmitForm` are TikTok standard events. Register `SignUp` and `CourseCompleted` as **custom events** in Events Manager before they can be goals.

| Event | Goal category | Primary / secondary |
| --- | --- | --- |
| `CompleteRegistration` (`course_registered`) | Sign-up | Primary |
| `SubmitApplication` (`course_access_requested`, application) | Submit lead form | Primary |
| `SubmitForm` (`generate_lead`) | Submit lead form | Primary |
| `SignUp` (`sign_up`) | Sign-up | Secondary |
| `CourseCompleted` (`course_completed`) | Other | Secondary |

## 3. Checking it works

1. Set a test pixel ID and have `VISITOR_COUNTRY_HEADER` carry a South African country code.
2. Load a page, then sign up, register for a course and complete a course.
3. **Meta Pixel Helper** (Chrome extension) shows the base code loading and each event firing on the page that triggers it. The **Test Events** tab of Meta Events Manager shows the same events arriving server-side, with parameters.
4. **TikTok Pixel Helper** shows the browser side. The **Test Events** tab of TikTok Events Manager confirms TikTok received them.
5. Set the header to a gated country, or leave it unset: neither pixel's script tag renders and neither extension reports anything.

## 4. For developers of a concrete project

- **Turning it off.** Leave `freedom_ls.meta_pixel` and `freedom_ls.tiktok_pixel` out of `INSTALLED_APPS` and drop their context processors. FLS's views still record events while `freedom_ls.google_tag` is installed.
- **Pages that do not extend `_base.html`** include `partials/meta_pixel.html` and `partials/tiktok_pixel.html` in the `<head>`, beside `partials/google_analytics.html`, and `partials/analytics_events.html` directly before `</body>`.
- **Your own events** recorded with `record_analytics_event` reach Meta or TikTok only if you add the name to that platform's `MAPPING`.
