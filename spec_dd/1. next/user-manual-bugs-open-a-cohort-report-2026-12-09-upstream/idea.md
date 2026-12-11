# The organisation switcher shows initials where the organisation has a logo

## Observed

In the educator interface, the **Organisation** box at the top of the sidebar shows "YB" in an
initials tile beside "Your Brand", on the trigger and on every option in its list. Your Brand has
a logo, a logo for dark backgrounds and a profile logo, and the PDF cohort report's cover shows
that logo.

## Expected

The switcher shows each organisation's logo in that tile, and initials only for an organisation
with no logo. An educator should recognise their organisation by its mark wherever the
interface names it, as learners already do on a course's organisation chip.

## Why it matters

The user manual shows partner organisations where their brand appears. Today the educator
interface never shows the organisation's logo, so the manual cannot show it either.

## Where it comes from

The scope switcher is the panel framework's `scope_switcher.html` partial. It draws
`label|initials` for every scope, and its `ScopeOption` carries only a label, a URL and whether
it is current, so neither FLS nor a project can pass a logo to it today. The change spans the
extracted panel framework package and FLS's organisation scope config.

## Until then

First Class LMS shadows the partial in `templates/panel_framework/partials/scope_switcher.html`
and draws the logo through its own `scope_logo` tag. Once the framework and FLS carry the logo,
that project override should go.

## Reproduce

1. Run `uv run python manage.py qa_create_cohort_report_tour` in First Class LMS.
2. Sign in as `naledi.dlamini@yourbrand.test` (password is the email).
3. Open the educator interface and look at the top of the sidebar.
