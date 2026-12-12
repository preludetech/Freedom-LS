# The Learners list cuts learner names short at desktop width

## Observed

On the educator interface's **Learners** page, at 1280 × 800, the **Learner** column shows
"Bea Le…", "Lara Le…", "Lena Le…" and "Luis Le…", and the emails as "l1@qa.t…". The
**Cohorts** and **Courses** columns beside it have room to spare. The full name shows only on
hover or in the quick view.

## Expected

At desktop width a learner's full name shows in the list. Truncation is for names too long to
fit, not for ordinary two-word names.

## Why it matters

The Learners list is how an educator finds a learner. Names cut to their first letters of the
surname are hard to tell apart, as with the four learners above. The user manual's captures of
this page show the cut names too.

## Reproduce

1. Run `uv run python manage.py qa_create_direct_messaging_scenario`.
2. Sign in as `org.admin@qa.test` (password is the email), with the browser window at
   1280 × 800.
3. Open the educator interface and select **Learners** in the sidebar.
