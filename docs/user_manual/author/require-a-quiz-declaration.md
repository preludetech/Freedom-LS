---
flow: quiz-declaration
audience: author
part: 1 of 2
url_paths: []
source_files:
  - claude_plugins/fls-content/skills/content-types/resources/form-files.md
  - claude_plugins/fls-content/validate/schema.py
  - docs/product/content-editing-workflow.md
  - docs/product/learner-experience.md
  - demo_content/functionality_demo_quiz_declaration/2. quiz with its own declaration/form.md
  - demo_content/functionality_demo_quiz_declaration/3. quiz with the default declaration/form.md
  - freedom_ls/form_engine/config.py
  - freedom_ls/form_engine/models.py
  - freedom_ls/form_engine/declarations.py
  - freedom_ls/form_engine/admin.py
  - freedom_ls/content_engine/validate.py
captured: 4226631fa
---

# How to require a quiz declaration

Make learners sign a declaration, in their own typed name, before every attempt at a quiz.

Part 1 of 2. Next: [How to sign a quiz declaration](../learner/sign-a-quiz-declaration.md).

## Who this is for

Course author. You need to be able to edit the course's content files and load them into the
learning system, or to hand them to the person who loads them.

## Before you start

- The quiz exists as a form folder: a `form.md` file and one numbered `.yaml` file per page.
- The form's `strategy` is `QUIZ`. Surveys and other forms can't ask for a declaration.
- No course uses the quiz as its application form. Applicants fill that form before they have an
  account, so the system can't ask them to sign.

## What the settings mean

Two settings in the quiz's `form.md` control the declaration.

| Setting | What it does | When to use it |
| --- | --- | --- |
| `requires_declaration` | `true` makes the learner sign before every attempt. Leave it out, or set `false`, for no declaration | An assessment where you need evidence that the learner said they did the attempt themselves |
| `declaration_text` | The words the learner reads and signs. Works only with `requires_declaration: true` | Your organisation has its own wording, or the quiz needs rules of its own |

When you leave `declaration_text` out, the learner sees the site's default declaration. Unless
whoever installs or configures your learning system has changed it, that text reads:

> I declare that I am the person signed in to this account and that I am completing this quiz
> attempt myself, without help from anyone else. I understand that a false declaration may lead
> to my result being withdrawn.

The default is one text for the whole site. You can't change it from a content file. Ask the
person who configures the system if every quiz should use different wording. Each quiz that sets
its own `declaration_text` keeps its own wording either way.

What the declaration leaves alone:

- The learner signs before every attempt, a re-sit included. A learner who leaves an attempt and
  comes back to it does not sign again.
- Each signature keeps the text the learner read, the name they typed, the time and their IP
  address. Changing the wording later doesn't change signatures already made. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- Administrators can read each signature, read-only, on the attempt's record in the Django
  admin. The educator interface does not show it yet.
- The typed name is not checked against the learner's account. The signature is the learner's
  statement, not proof of who sat the quiz.
- The questions, the marking and the pass mark don't change.

## Steps

1. In the quiz's `form.md`, add `requires_declaration: true` to the front matter, between the two
   `---` lines. To use your own wording, add `declaration_text` too. This example sets its own
   two-paragraph text.

   ```yaml
   ---
   content_type: FORM
   strategy: QUIZ
   title: Quiz with its own declaration
   quiz_pass_percentage: 50
   quiz_show_incorrect: true
   requires_declaration: true
   declaration_text: |-
     I declare that I am the person named below and that the answers I give are my own work.

     I understand that sharing the questions or answers with others is a breach of the assessment rules.
   ---
   ```

   Start the text with `|-` and indent each line by two spaces. A blank line inside it starts a
   new paragraph on the learner's screen.

   To use the site's default text instead, write `requires_declaration: true` and leave
   `declaration_text` out.

2. Check the content folder. Replace `<content folder>` with the folder that holds your
   courses.

   ```bash
   uv run python manage.py content_validate <content folder>
   ```

   The check stops with an error when the settings can't work as written:

   - either setting on a form that is not a quiz;
   - `declaration_text` without `requires_declaration: true`;
   - `requires_declaration: true` on a quiz a course uses as its application form.

   For example, `declaration_text` on a quiz that doesn't require a declaration gives:

   ```text
   Problem: Value error, declaration_text should only be set when requires_declaration is true (in <content folder>/<course>/<quiz>/form.md)
   ```

3. Commit your changes, then load them. Replace `<content folder>` and `<site name>` with your
   own values.

   ```bash
   git commit -am "Require a declaration on the module quiz"
   uv run python manage.py content_save <content folder> <site name>
   ```

   The load refuses files that are not committed. A new file needs its ids written in first:
   run the load once with `--generate-uuids`, then commit the result.

## Result

The next time any learner starts the quiz, a declaration page comes before the first question.
They tick **I make this declaration.**, type their full name and select **Sign and start**.

To turn the declaration off, remove both lines, then commit and load again.

## What happens next

Learners sign before each attempt. See
[How to sign a quiz declaration](../learner/sign-a-quiz-declaration.md).

## Related pages

- [How to sign a quiz declaration](../learner/sign-a-quiz-declaration.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to shuffle a quiz](shuffle-a-quiz.md)
- [Course author pages](index.md)
