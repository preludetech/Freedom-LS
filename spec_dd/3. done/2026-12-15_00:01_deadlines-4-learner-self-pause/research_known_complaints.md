# Research: known complaints about self-service pause, freeze and deferral

Unit `known_complaints` for the learner self-pause spec. Builds on, and does not repeat,
`spec_dd/1. next/deadlines/research_deadlines_user_sentiment.md` section c.

## Evidence limits

Web search found vendor help pages, consumer-press reports and a few forum threads. It found no
Reddit threads. Nothing found is about pause in an LMS with deadlines specifically; most evidence is
subscription and gym products, so it is by analogy. Where a point rests on a vendor doc and not a
complaint, it says so. Money complaints (billing resumes) are shown only for the shape of the failure:
FLS takes no payment, so the equivalent harm is a lost deadline or lost access.

## Learner and subscriber complaints

1. **Pause requires a human or a physical visit.** Gym members were told to freeze or suspend in person
   or by certified letter, and were sent back and forth after trying. Washington Sports Club required
   suspensions in person (https://dcist.com/story/20/04/07/while-other-gyms-freeze-fees-washington-sports-club-takes-members-on-wild-ass-goose-chase-to-cancel-contracts);
   a Planet Fitness member was told to visit or write even to freeze
   (https://whyy.org/articles/putting-planet-fitness-membership-on-hold-during-pandemic-becomes-silly-ordeal-for-delaware-woman).
   Course platforms get the same complaint about support: Coursera reviewers say no human can be
   reached (https://ie.trustpilot.com/review/coursera.com).
2. **Surprise resume, no warning.** A Zwift user found their membership restarted for two months
   without notice after pausing (https://forums.zwift.com/t/billed-extra-for-the-last-two-months/504153).
   A Zoom user cancelled because no reminder said billing had resumed
   (https://community.zoom.com/t5/Billing-Account-Management/No-notification-for-resumption-of-billing-for-paused-account/m-p/130055).
3. **Cannot undo or change the pause from the paused state.** Whoop users reported that once paused
   there was no way to cancel, and the plan renewed on resume
   (https://www.community.whoop.com/t/billing-cancel-issues/11742). Udacity does allow early resume
   anytime, but with immediate consequences for the next period, which a learner must read in the
   docs (https://support.udacity.com/hc/en-us/articles/30477053848845-Pausing-Subscription).
4. **Unclear what the deadline is after resume.** A DeepLearning.AI forum thread shows learners whose
   Coursera deadlines passed being given a reset popup, or told to contact support
   (https://community.deeplearning.ai/t/unable-to-reset-deadline-for-gans-specialization-courses/736274).
   Weak evidence for a platform-wide pattern; it does show deadline state after a gap is a support
   topic. Codecademy's pause docs explain the access boundary (access runs to the next billing date,
   auto-resume at the end) but not dates
   (https://help.codecademy.com/hc/en-us/articles/360009593874-How-is-pause-different-from-cancel).
5. **Access rules during pause surprise people.** Udacity removes classroom content during a pause
   though progress is kept (support link in 3); Codecademy keeps access until the pause starts. Vendors
   state this in help pages, which suggests it is asked often. No complaint thread found, so treat as
   a vendor-documented risk, not a measured one.
6. **Eligibility limits found late.** Codecademy allows pause on monthly plans only
   (https://help.codecademy.com/hc/en-us/articles/360009593874-How-is-pause-different-from-cancel).
   Gym and membership docs state caps in policy pages, not at the control. Kajabi notes a cap on
   length does not cap count, so owners need both (https://help.kajabi.com/articles/contacts/manage-your-contacts/let-customers-pause-their-own-subscriptions.md).
   No direct complaint quote found about "told only on refusal"; this is inference.
7. **Reason fields.** No source found complaining about reason fields on pause. Gym reporting shows
   members forced to invent health reasons to get out of contracts
   (https://www.yourtango.com/self/woman-forced-lie-about-familys-health-cancel-gym-membership),
   which suggests a mandatory reason invites made-up reasons when the stakes feel high. Inference only.

## Administrator and operator complaints

8. **Pauses bypassing or not counting against limits.** Roller treats admin-made pauses as an override
   that does not count against the guest's pause limit
   (https://mysupport.roller.software/docs/pause-memberships-in-venue-manager-and-online-accounts-beta-1).
   Uscreen has no limit on pause count by default
   (https://help.uscreen.tv/en/articles/4316083-pausing-reactivating-subscriptions). Both are vendor
   docs, not complaints; they show the staff-pause-versus-allowance question is a real design choice.
9. **Not knowing who is paused.** MembershipWorks advises a separate "Paused" level so owners can
   track paused members (https://membershipworks.com/how-to-pause-membership-indefinitely/), which
   implies the default state is invisible. No source found on abuse by repeated pausing beyond the
   count-cap options above.

## What this implies for the spec

- **Control is always findable.** Place it on the course detail page, no support step. When off, show
  nothing; when unavailable for a reason the learner can fix, say why.
- **Show limits before the action.** Show "N pauses left, up to D days each" at the control, so a
  limit is never discovered by refusal. When a layer sets no limit, say "no limit". A refusal names
  the limit hit and the numbers.
- **Warn before resume.** A planned resume date must be shown on detail and card, and the learner told
  at pause time what happens on that date. Spec 5 reminders do not run while paused, so the screen
  copy is the only warning; it should say the course reopens on that date. If there is no planned
  date, say the pause ends at the maximum length and give that date.
- **Resume early, plainly.** Show a Resume button on the banner, with the new deadline previewed
  before confirming ("Resume now: due date becomes X").
- **Show the new deadline.** After resume, show the shifted dates on the page and in the
  confirmation. Never leave the learner to find it.
- **State what stays open while paused.** The banner says the clock is stopped, content cannot be
  opened, results stay visible. This is spec 3's behaviour; the copy must match it exactly.
- **Reason field is light.** One required free-text or short list, labelled as visible to staff, with
  a sentence on why. No proof or document demands. This is a design choice from inference, not
  evidence.
- **Staff pauses and allowance.** Decide and state whether a staff-made pause counts against the
  learner's `max_pauses`, and show the learner the same count the check uses. Never let the displayed
  and enforced counts differ.
- **Dashboard state is unambiguous.** The card shows "Paused" with resume date, distinct from "access
  ended", and a paused course never reads as overdue.
- **Admin visibility.** Staff-visible reason and pause history already settled; spec 6 should
  surface paused learners. Webhooks give outside systems the signal; no staff notification here.

status: ok
