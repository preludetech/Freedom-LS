# Answers: panel-framework-dialogs-without-javascript

Asked by `/sdd:start` before the spec was written.

- Q: With JavaScript off, should submitting the dialog work too, or only opening it? → A: Both. Opening and submitting work without JavaScript: the dialog's form does a plain POST that returns the person to the page, and a validation error re-renders the page with the dialog open and the errors in it. (asked up front)
- Q: Are quick-view triggers (the `#quick-view` side sheet) in scope, or only the dialogs that open in `#app-modal`? → A: Only the `#app-modal` dialogs listed in the idea; quick view is out of scope. (asked up front)
- Q: When the dialog is shown over its page with JavaScript off, should the page underneath and the Cancel link keep the state the person was in (filters, sort, page number, tab)? → A: Yes, keep the person's state: the trigger carries the same-site-checked URL of the page it came from, used for both the page underneath and Cancel. (asked up front)
- Q: Should the multi-step and search dialogs (Add role, change role, change cohorts, move to cohort) work fully with JavaScript off, pickers and staff search included? → A: Yes. Each picker or search gets a submit shown only with JavaScript off that re-posts the step. (asked after the spec review)
- Q: Should a dialog trigger stay a plain link, or be a link with `role="button"`? → A: A plain link. (asked after the spec review)
- Q: With JavaScript off, should the page behind an open dialog be `inert`, including the existing bulk-action confirmation? → A: Yes, on both, with an upgrade note for hosts that do not extend `shell/base.html`. (asked after the spec review)
