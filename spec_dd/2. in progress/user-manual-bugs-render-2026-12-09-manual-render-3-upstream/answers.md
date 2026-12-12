# Answers: user-manual-bugs-render-2026-12-09-manual-render-3-upstream

Asked by `/sdd:start` before the spec was written.

- Q: Bug 2, should the course category description render Markdown or stay plain text? → A: Render it as inline Markdown on the learner dashboard. (asked up front)
- Q: Create the `TopicProgress` row in `view_course_item` after the gates, or re-run `_player_chrome_context` after `view_topic` writes it? → A: Leave the choice to the plan. (asked after the spec review)
- Q: If the `htmx:oobErrorNoTarget` cause lies outside Requirement 4's likely files, may the implementer fix it there? → A: Yes, fix it wherever the cause is. (asked after the spec review)
- Q: Keep the First Class check for Bug 1 (`qa_manual_learner_courses`, 14% after the first topic) in Success criteria? → A: Keep it. (asked after the spec review)
