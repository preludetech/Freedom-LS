# Research: reference implementations

How other systems stop a suspended member from undoing the suspension through self-service join. Web-fetched facts are marked with a URL. Items marked (unverified) are from memory and the fetched pages did not confirm them.

## Summary table

| System | What is suspended | Self-service join blocked? | What the member sees | Who restores |
|---|---|---|---|---|
| Moodle | Account (`suspended`), or one enrolment (status Suspended) | Suspended enrolment is not reactivated by the self enrolment plugin (unverified) | Cannot access the course; data kept | Teacher or admin edits the enrolment |
| Canvas | Enrolment state "inactive" | Enrolment stays inactive until staff reactivate it | Course no longer accessible or listed as active | Teacher or admin reactivates |
| Open edX | Account disabled, or enrolment `is_active=False` (unenrolled) | Enrolment can be reinstated by the learner; closing enrolment blocks it | Account disable blocks login | Support tool, staff |
| Google Workspace | User account suspended | Yes, no self-restore | Cannot sign in or use services | Admin only, with exceptions |
| GitHub org | Member removed | Yes, must be invited again | No access; data kept 3 months | Owner re-invites and restores |
| Slack | Account deactivated | Yes, deactivated accounts cannot rejoin by themselves (unverified, not fetched) | Cannot sign in | Admin reactivates |

## Moodle

- Suspended enrolments are a separate per-course state from unenrolment. Per the docs, suspended users cannot access their courses but their data is preserved, and a teacher changes status via Enrolled users > Edit enrolment. https://docs.moodle.org/405/en/Unenrolment
- The Self enrolment page documents only course-wide switches ("Enable existing enrolments"), nothing per-user. It does not say what happens when a suspended user tries to self-enrol. https://docs.moodle.org/405/en/Self_enrolment
- From memory of `enrol_self` (unverified): the plugin treats an existing `user_enrolments` row as "already enrolled" and does not rewrite its status, so self-enrolment cannot flip a suspended enrolment back to active. The enrolment page is not offered or it errors. Check `enrol/self/lib.php` (`can_self_enrol`, `enrol_self`) before relying on this.
- Account-level suspension (`user.suspended`) blocks login altogether, so self-enrolment is unreachable.
- Pattern: reactivation is a staff edit on the enrolment row. The self-service path never writes to an existing row's status.

## Canvas

- Staff can deactivate an enrolment; the user keeps their data but loses access, and staff reactivate it. Concluded enrolments are read-only. Page for the user-in-course flow: https://community.instructure.com/t5/Canvas-Basics-Guide/How-do-I-deactivate-or-reactivate-a-user-in-a-course/ta-p/1021 (the fetch returned 404, so the claims here come from search snippets and memory, unverified).
- Open self-enrolment (course link or join code) is for users who are not already enrolled. An inactive enrolment is an existing enrolment, and I recall that joining does not change it (unverified).
- Pattern: the state lives on the enrolment, and only staff APIs or UI transition it.

## Open edX

- Unenrolling keeps learner state in the database and it is reinstated if the learner re-enrols. Blocking re-enrolment requires closing course enrolment. So there is no per-learner "banned from self-enrolling" state at the enrolment level. https://open-edx-building-and-running-a-course.readthedocs.io/en/latest/manage_live_course/course_enrollment.html
- Per-learner blocking is done at account level via the support Manage User tool, which disables login. https://discuss.openedx.org/t/restrict-login-to-the-platform-for-individual-user/7784
- Pattern: this is the anti-example for this spec. Self re-enrolment reinstates the old enrolment, which is what FLS does today.

## Google Workspace

- Only an administrator with User management privilege can restore a suspended user, from the Admin console, by CSV or by Admin SDK. Accounts suspended for abuse or Terms of Service violations cannot be restored by anyone. Some suspensions (unverified sign-in) allow recovery by the user through CAPTCHA or verification. Suspended users lose access to services; the page does not give the message text. https://knowledge.workspace.google.com/admin/users/restore-a-suspended-user
- Pattern: the member has no self-service route back. The exception is a machine-triggered suspension, not a staff decision.

## GitHub organisations

- Removing a member saves their membership data for three months. An owner who invites them to rejoin within that window can restore their data. Rejoining needs an owner's invitation, so the member cannot rejoin on their own. https://docs.github.com/en/organizations/managing-membership-in-your-organization/removing-a-member-from-your-organization
- Pattern: re-entry is an explicit staff action (invite), and kept data is restored only through it.

## Slack

- Not fetched. From memory (unverified): a deactivated account cannot sign in. Only an Owner or Admin reactivates it, and it comes back with prior channel memberships. Invite links and join-by-email-domain do not reactivate it.

## Takeaways for FLS

1. Every system keeps the suspended state on the membership or enrolment row and lets only a staff-side action change it. None lets the join flow quietly flip it. This matches the settled decisions in `idea.md`.
2. Open edX is the one system where learner-driven re-enrolment restores old state, and it needs a course-wide enrolment close to prevent it. That is the behaviour FLS has today.
3. The sources describe silent blocking (Moodle, Google, Slack) rather than informative messages. FLS's answer, a visible course with "Your access through <organisation> is paused. Contact them to restore it.", is more helpful than the references. None of the fetched pages documents message text, so there is no precedent to copy.
4. Scoping: Moodle and Canvas scope suspension to one course enrolment, and Google, GitHub and Slack to one tenant. A per-organisation suspension that leaves other organisations unaffected is consistent with this.
5. GitHub keeps data on removal and restores it only on staff re-invite. This mirrors FLS's "registrations, cohort memberships and progress come back on reactivation".

status: ok
