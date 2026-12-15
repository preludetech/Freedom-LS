# Known complaints: deactivated learners and self-enrolment

Evidence is thin. Searches found vendor docs and a few forum threads, not many direct complaints about a suspended person getting back in by self-enrolling. Items marked "inferred" are my reading of the sources, not quoted complaints.

## Admin side

- **Suspension is overridden by another path.** Atlassian says that if a user is suspended in the identity provider, Atlassian keeps them suspended even when an admin unsuspends them in the UI. Admins find this confusing, so the source of truth for the status needs to be clear. https://community.atlassian.com/forums/Jira-questions/Jira-SSO-Validation/qaa-p/3217578
- **Invites to deactivated accounts are refused until reactivated.** Atlassian blocks re-inviting a deactivated user. Reactivation has to be a separate, explicit staff step. This matches the "only staff reactivate" rule in the idea. https://support.atlassian.com/jira/kb/troubleshoot-invite-error-messages-for-deactivated-suspended-invitees/
- **Reactivation not available, or not working.** Several Atlassian threads ask why a deactivated user can't be reactivated, or why they stay suspended after being recreated. Staff want one obvious Reactivate action, and a clear reason when it is unavailable. https://community.atlassian.com/forums/Trello-questions/User-suddenly-deactivated-and-Reactivate-button-is-not-available/qaa-p/3235383 and https://community.atlassian.com/forums/Opsgenie-questions/User-is-suspended-even-after-recreating/qaq-p/3152725
- **Automation can quietly reverse a suspension** (inferred). Both the Atlassian restore API and the Google Workspace Directory API flip accounts back to active. A script that does this without checking why the account was suspended undoes the staff decision. That is the `ensure_learner` problem in the idea. https://www.toriihq.com/articles/how-to-reactivate-user-google-workspace
- **Re-enrolment loses course state.** Moodle's docs say a re-enrolled user can lose manually allocated groups, and forum subscriptions reset. Grades must be restored by ticking "Recover user's old grades". Moodle therefore separates suspending an enrolment, which keeps data, from unenrolling, which doesn't. FLS's choice to keep registrations, cohorts and progress on deactivation is the better design. https://docs.moodle.org/405/en/Unenrolment
- **Self-enrolled users showing as suspended with no clear cause.** One Moodle thread has learners appearing suspended after logging back in, probably from enrolment duration or a rule. Admins want to see why a status changed. This points to the audit-log complaint: log who and what changed it, and don't record a learner's own action as a "system" reactivation. https://moodle.org/mod/forum/discuss.php?d=473660

## Learner side

- **Opaque lockout messages.** Absorb shows "access is unavailable" with no reason. AbilityLMS says "contact your learning administrator". Nothing says who that is. https://support.absorblms.com/hc/en-us/articles/54752132480787-The-Suspended-Status and https://abilitylms.freshdesk.com/support/solutions/articles/33000258412-what-to-do-when-you-exceed-login-attempts
- **Vendor support can't help.** NROC tells deactivated learners that its staff can't reinstate an account an LMS administrator deactivated. The learner is sent to find the right person. A message that names the organisation and a contact avoids this. https://support.nroc.org/hc/en-us/articles/4412780972823-Account-Deactivated-or-Archived
- **Unexplained "inactive, contact admin" errors.** An Adobe Learning Manager user got an inactive-account error with no cause shown. https://community.adobe.com/questions-471/my-user-state-is-deleted-247346
- **Account suspended with no explanation** (Khan Academy). https://support.khanacademy.org/hc/hy/community/posts/4408779538701-Account-suspended
- **Losing progress** (inferred from Moodle). Learners fear that deactivation or re-enrolment resets their work. Say on screen that progress is kept.
- **A block in one organisation spilling into another** (not found). No source describes this. Atlassian says reactivation belongs to the owning organisation, which supports scoping the block per organisation. https://community.atlassian.com/forums/Trello-questions/User-suddenly-deactivated-and-Reactivate-button-is-not-available/qaa-p/3235383

## Takeaways for the open questions

1. Refusal message: name the organisation and give a contact route. Avoid a bare "access denied", and avoid hiding the course, which looks like a bug.
2. Scope the deactivation to the organisation. No source argues for a block that crosses organisations.
3. Make reactivation explicit everywhere, with no side-effect reactivation. Log the acting staff member.
4. Telling staff about a blocked sign-up attempt is a plausible extra. No source asks for it.

status: ok
