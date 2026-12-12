# Research: reference implementations of learner self-pause

Question: how do products let a user pause a time-limited enrolment or subscription themselves, within limits? Existing effort research (gym freezes, subscription sentiment, LMS landscape) is in `spec_dd/1. next/deadlines/research_*.md` and is not repeated.

## Findings

| Product | Who pauses | Limits | Resume date | At the cap / early resume | Reason | Paused state |
|---|---|---|---|---|---|---|
| Stripe customer portal (self-serve pause) | Customer, if the operator enables it | One pause per subscription per 12 months (live mode). Operator picks up to 5 fixed durations, each up to 3 years; default 1 month | Always set, chosen from the operator's list. No free date | Auto-resumes at the end. Customer can resume early or remove an upcoming pause. Pause starts at the end of the billing period | Not collected | Portal shows pause and resume dates. Status is `paused`. Events `customer.subscription.paused` and `.resumed` |
| Stripe API `pause_collection` (operator-side) | Operator | None built in | `resumes_at` optional. Without it, paused until unset | Auto-resume if `resumes_at` is set. Unsetting the field resumes at once | Not collected | Subscription stays `active`, so it is a billing flag, not an access state |
| Chargebee | Operator by default. Portal pauses with no date picker | None built in | Optional. No date means indefinite. Date can be edited later (remove the scheduled resumption first) | Auto-resume on the date. `Resume Subscription` API resumes early | Not collected | Paused status |
| Recharge | Customer, via the cancel flow, when enabled | Operator configures the lengths (day, week or month). No count cap found in the docs | Chosen from the configured intervals | Next charge date moves. Skip-next-charge is the lighter alternative | Cancellation reasons only; pause is an alternative offered on cancel | Next charge date changes |
| Audible | Member | Once per 12 months. 30, 60 or 90 days (a third-party source gives 90 days total). Varies by country | Length chosen up front | Resumes automatically | Not seen | Not seen |
| Codecademy | Member on a monthly plan (not annual) | 1 to 3 months | Chosen length | Resumes automatically. Can unpause early from account settings, which restores access at once | Not seen | Not seen |
| Udacity | Learner | Up to 90 days a time (one article says 1 to 3 months). Cannot extend once started | Fixed up front | Auto-resume. Progress is kept | Not seen | Not seen |
| Duolingo streak freeze | Learner | Equip up to 2 freezes at a time (more at higher streaks, per a third-party source). Must be equipped before the missed day | Not applicable | A freeze is consumed automatically | None | Streak shows frozen |
| Moodle | Teacher or manager suspends, not the learner. Learners can only unenrol (`unenrolself`) | None | Enrolment end date, separate from suspension | Not applicable | None | "Suspended" blocks access and keeps data |
| University leave of absence (UNMC, Arizona, Walden) | Student requests | Deferral once and not extendable (Arizona). Up to 1 year (UNMC). Leave time does not count toward program length (Walden) | Stated in the request | Staff approve | Required in the request | Not applicable |

Open edX and Springboard: no public self-pause feature found. Coursera Plus: no help page could be fetched (403).

## Patterns

- Count limits are small and per period: once per 12 months (Stripe portal, Audible) or once per deferral (Arizona). A rolling window is the common form, not a lifetime total.
- Length is capped and often fixed: a menu of durations (Stripe, Audible, Recharge) or a maximum (Udacity, 90 days). Few products allow an open-ended self-pause. Stripe offers indefinite only to the operator.
- Every self-serve product resumes automatically at the end, and all allow early resume. Udacity bars extension.
- Self-serve flows do not collect a reason. Reasons appear only in cancel flows (Recharge) or where staff approve (university leave).
- Self-serve is an operator-enabled switch (Stripe portal), matching the policy-gated design in the idea.
- Stripe tells the integrator to suspend or restore access on paused and resumed events. FLS's spec 3 webhooks match this.
- The pause shows up as its own status with both dates visible (Stripe portal).

## What this implies for the spec

1. Enforce the count against pauses taken, and decide the window. The references use a rolling 12 months, while `max_pauses` is a plain total. Keep the total, and say so.
2. The "no resume date means the pause lasts until someone resumes" rule needs the length cap to bite. Most references have no open-ended self-pause. The idea says an open pause stays "inside the maximum length", so spec 3 or this spec needs an auto-resume at `max_pause_days`. Check which one owns it.
3. Show the allowance before the pause: remaining pauses, and the longest allowed length or the latest resume date. Stripe shows both dates in its summary before confirming.
4. Validate the planned resume date against the cap on the server and return 422 with the limit stated. A date field with `max` set is a convenience only.
5. The required reason is stricter than every self-serve reference. It is a product choice, so keep it. Make it a short free text, or a choice list plus an "other" free text. Recharge's cancel reasons are the nearest model.
6. Early resume is universal, so keep it as one button on the banner. No limit applies to resuming.
7. Show the paused state with the planned resume date, or the latest possible one when there is none, on course detail and the dashboard card.
8. A pause that starts immediately, not at the end of a period, is simpler. Stripe defers because of billing, which FLS does not have.

## Sources

- https://docs.stripe.com/customer-management/pause-subscriptions
- https://docs.stripe.com/billing/subscriptions/pause-payment
- https://www.chargebee.com/docs/billing/2.0/subscriptions/pause-subscription
- https://www.chargebee.com/docs/billing/2.0/kb/billing/edit-the-resumption-date-of-a-paused-subscription
- https://support.getrecharge.com/hc/en-us/articles/360008830333-Customer-cancellation-and-retention-strategies
- https://help.audible.com.au/s/article/how-often-can-i-place-my-membership-on-hold
- https://help.codecademy.com/hc/en-us/sections/360002034793-Pause
- https://support.udacity.com/hc/en-us/articles/30477053848845-Pausing-Subscription
- https://support.udacity.com/hc/en-us/articles/44221752316557-General-Program
- https://blog.duolingo.com/improving-the-streak
- https://docs.moodle.org/en/Enrolment_FAQ
- https://nursing.arizona.edu/policies/deferral-policy-bsn-mepn-programs
- https://catalog.unmc.edu/nursing/student-policies/Leave-of-Absence-and-Deferral-of-Admission-for-Professional-Graduate-Nursing-Students/
- https://academics.waldenu.edu/handbook/academic-progress-grading/leave-of-absence

Caveat: Audible, Codecademy and Udacity figures come from search snippets, because the help pages returned 403. Check them before quoting.

status: ok
