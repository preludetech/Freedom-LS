# User manual bugs found documenting message-a-learner

Found while driving the `message-a-learner` manual flow in the browser at 1280x800, signed in as
an educator (`edu@qa.test`, seeded by `qa_create_direct_messaging_scenario`).

## The Messages panel opens behind the learner quick view

**Observed:** with a learner's quick view open on the educator **Learners** page, selecting the
speech bubble icon in the header opens the **Messages** panel underneath the quick view. The
quick view covers the panel's right-hand part, including **See all messages**, so the educator
cannot select it. A click on **See all messages** lands on the quick view's message bubbles
instead.

**Expected:** the header's **Messages** panel opens on top of everything on the page, as it does
when no quick view is open.

**Steps to reproduce:**

1. Sign in as an educator and open the educator interface.
2. In the sidebar, select **Learners**.
3. Select the eye icon on any learner's row. The quick view opens on the right.
4. Select the speech bubble icon in the header.
5. Try to select **See all messages** at the bottom of the **Messages** panel.

The manual's "From the Messages page" step starts from the speech bubble, so a reader who has
just used the quick view runs into this.
