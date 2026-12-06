# User manual bugs found documenting inactivity-auto-exit

Found while driving the `inactivity-auto-exit` manual flow in the browser at 1280x800, as the
learner `qa-decl-a@example.com` (seeded by `qa_create_quiz_declaration_scenario
--extra-course-slug functionality-demo-presence-rule`) and the administrator
`demodev@email.com`. The presence rule itself behaved as specified: notice, warning dialog,
sign-out and dashboard exits, both callouts and the admin records.

## The course card's "Next up" names a course part, not the page it opens

**Observed:** on the learner **Dashboard**, the card for **Functionality Demo - presence rule**
reads **Next up: Enforced part**. Selecting the card opens **Presence quiz**, the quiz inside that
part. On another course with no parts, the same line names the quiz the card opens.

**Expected:** **Next up** names the page the card opens, here **Presence quiz**.

**Steps to reproduce:**

1. Run the seed above, then sign in as `qa-decl-a@example.com`.
2. On the **Dashboard**, under **In progress**, select the right arrow until the presence rule
   course shows.
3. Read the card's **Next up** line, then select the card.

`_annotate_next_up` in `freedom_ls/learner_interface/views.py` flattens the course index with
each part ahead of its children, so an in-progress part with a URL wins over its own child.

## The Auto exits admin shows internal text for the page

**Observed:** in the Django admin, **Learner progress > Auto exits** shows the **Collection item**
column as, for example, **Enforced part - Inherits the part rule (order=0)** and **Functionality
Demo - presence rule - Start here (order=0)**. The record page shows the same text.

**Expected:** an administrator reading the record for an audit sees the page's title and where it
sits, without the internal **(order=0)** suffix. The column label **Collection item** is also not
a term the manual or the learner interface uses for a page.

**Steps to reproduce:**

1. Let a presence rule take a learner off a page, for example by leaving **Start here** in the
   demo course untouched for 45 seconds.
2. Sign in as an administrator and open **Admin Panel > Learner progress > Auto exits**.
3. Read the **Collection item** column, then open the row.
