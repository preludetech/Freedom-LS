# Answers: user-manual-bugs-render-2026-12-09-manual-render-4-upstream

Asked by `/sdd:start` before the spec was written.

- Q: Bug 4, how should the two 'Accounts' admin groups be told apart? → A: Give allauth's group its own name, such as 'Email addresses', through a custom AppConfig, and leave FLS's 'Accounts' group as it is. (asked up front)
- Q: Bug 3, what should the Pass mark column show for a quiz with no pass mark? → A: A dash. (asked up front)
- Q: What happens if bug 2 cannot be reproduced in FLS at 1280x800? → A: A failing Playwright test comes first; if none can be made to fail, record that, make no guessed fix, and report back. (asked during spec_from_idea)
- Q: Should the cohort-admin fix for bug 1 cover the attempt review page? → A: Yes: test it as a cohort admin, and widen the page's own check to the learner if it is organisation-scoped. (asked during spec_from_idea)
- Q: Which model does the bug 6 label lookup read? → A: The abstract `DeadlineConfigFields`. (asked during spec_from_idea)
- Q: Apply the spec review's editorial trims? → A: Yes, all of them. (asked during spec_from_idea)
