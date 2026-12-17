# Answers: organisation-switcher-initials-match-mark

Asked by `/sdd:start` before the spec was written.

- Q: How should the Organisation switcher get its initials from `Organisation.initials`? → A: Add a framework hook to django-panel-framework's `ScopeConfig`, next to `image_url_of`, that returns a scope's initials and falls back to an icon when it returns nothing; FLS points it at `Organisation.initials` (asked up front)
- Q: Should a blank label on a host that leaves `initials_of` unset draw the icon, or keep today's empty tile? → A: The icon (asked after the spec review)
- Q: Should the work add a browser check that `NO` and the icon fit the 24px tile? → A: No; the HTML-level tests and `/sdd:do_qa` suffice (asked after the spec review)
