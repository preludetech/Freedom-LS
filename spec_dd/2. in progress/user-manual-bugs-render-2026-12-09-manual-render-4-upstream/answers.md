# Answers: user-manual-bugs-render-2026-12-09-manual-render-4-upstream

Asked by `/sdd:start` before the spec was written.

- Q: Bug 4, how should the two 'Accounts' admin groups be told apart? → A: Give allauth's group its own name, such as 'Email addresses', through a custom AppConfig, and leave FLS's 'Accounts' group as it is. (asked up front)
- Q: Bug 3, what should the Pass mark column show for a quiz with no pass mark? → A: A dash. (asked up front)
