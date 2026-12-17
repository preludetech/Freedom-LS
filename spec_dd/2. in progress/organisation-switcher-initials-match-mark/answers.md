# Answers: organisation-switcher-initials-match-mark

Asked by `/sdd:start` before the spec was written.

- Q: How should the Organisation switcher get its initials from `Organisation.initials`? → A: Add a framework hook to django-panel-framework's `ScopeConfig`, next to `image_url_of`, that returns a scope's initials and falls back to an icon when it returns nothing; FLS points it at `Organisation.initials` (asked up front)
