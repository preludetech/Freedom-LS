# Answers: qa-declaration-scenario-first-run-error

Asked by `/sdd:start` before the spec was written.

- Q: The cause is already fixed on main; what should this spec cover? → A: Add only the missing regression test: a first run of `qa_create_quiz_declaration_scenario` with `--extra-course-slug` on an empty database logs no traceback, and a second run also completes. (asked up front)
