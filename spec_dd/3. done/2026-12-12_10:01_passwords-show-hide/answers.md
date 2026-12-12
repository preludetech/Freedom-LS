# Answers: passwords-show-hide

Asked by `/sdd:start` before the spec was written.

- Q: The idea names allauth pages, but FLS also has password fields outside allauth (the account-settings password panel and the course-application claim page). Which pages get the show/hide eye? → A: Every field where users type their own password: allauth pages plus the account-settings password panel and the claim page (asked up front)
- Q: On a form with two password fields (new password and confirm), how should the eye toggle behave? → A: One eye per field, each independent of the other (asked up front)
- Q: Which icon shows while the password is hidden? → A: An open eye means "click to show"; a crossed or closed eye shows while the password is visible. The icon names the action (asked up front)
- Q: Should the Django admin's password fields also get the eye? → A: Yes, the admin login page too (asked while the research ran)
