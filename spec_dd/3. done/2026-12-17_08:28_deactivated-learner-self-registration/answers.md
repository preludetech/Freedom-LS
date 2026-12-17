# Answers: deactivated-learner-self-registration

Asked by `/sdd:start` before the spec was written.

- Q: What should a deactivated learner see when they try to sign up for an open course? → A: The course stays visible, and signing up shows "Your access through <organisation> is paused. Contact them to restore it." (asked up front)
- Q: A learner is deactivated in one organisation but active in another that the course is also open to. Can they still sign up through the active one? → A: Yes. Deactivation applies to one organisation only, so the registration goes to the organisation where they're active. (asked up front)

Asked after the spec was written.

- Q: When a learner is deactivated in organisation A, has no Learner in the default organisation, and signs up for a public course A owns, should they register through a new default-organisation Learner? → A: Yes. Their Learner in A stays deactivated.
- Q: Should staff be told when a deactivated learner tries to sign up? → A: No. This spec doesn't build it.
- Q: Should the refusal show as a toast or as a plain line under the course page's CTA? → A: A warning toast on the course page after the redirect.
