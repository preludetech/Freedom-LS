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
captured: 009e141c1
---

# How to require a quiz declaration

Make learners sign a declaration, in their own typed name, before every attempt at a quiz.

Part 1 of 2. Next: [How to sign a quiz declaration](../learner/sign-a-quiz-declaration.md).

## Who this is for

Course author.

## Settings

Both are quiz settings. Surveys and other forms can't ask for a declaration.

| Name | Type | Description | Required | Examples |
| --- | --- | --- | --- | --- |
| `requires_declaration` | `true` or `false` | `true` makes the learner sign before every attempt. Use it on an assessment where you need evidence that the learner said they did the attempt themselves. Left out, there is no declaration | No | `true` |
| `declaration_text` | Text | The words the learner reads and signs. A blank line starts a new paragraph. Left out, the learner sees the site's default declaration | No | `I declare that I am the person named below and that the answers I give are my own work.` |

## Choosing the wording

| Name | Type | Description |
| --- | --- | --- |
| `declaration_text` | Text | The words the learner reads and signs |

Set your own wording when your organisation has its own, or the quiz needs rules of its own.

When you leave `declaration_text` out, the learner sees the site's default declaration. Unless
whoever installs or configures your learning system has changed it, that text reads:

> I declare that I am the person signed in to this account and that I am completing this quiz
> attempt myself, without help from anyone else. I understand that a false declaration may lead
> to my result being withdrawn.

The default is one text for the whole site, and a course author can't change it. Ask the person
who configures the system if every quiz should use different wording. Each quiz that sets its
own `declaration_text` keeps its own wording either way.

## When learners sign, and what is kept

| Name | Type | Description |
| --- | --- | --- |
| `requires_declaration` | `true` or `false` | `true` makes the learner sign before every attempt |

- The learner signs before every attempt, a re-sit included. A learner who leaves an attempt and
  comes back to it does not sign again.
- Each signature keeps the text the learner read, the name they typed, the time and their IP
  address. Changing the wording later doesn't change signatures already made. See
  [About quiz attempt records](../reference/about-quiz-attempt-records.md).
- The typed name is not checked against the learner's account. The signature is the learner's
  statement, not proof of who sat the quiz.
- The questions, the marking and the pass mark don't change.

## What is checked

| Name | Accepted values |
| --- | --- |
| `requires_declaration` | `true` or `false`, on a quiz only |
| `declaration_text` | Any text, on a quiz that sets `requires_declaration` to `true` |

A declaration is also refused on a quiz that a course uses as its application form. Applicants
fill that form before they have an account, so the system can't ask them to sign.

## What learners see

A declaration page comes before the first question. The learner ticks
**I make this declaration.**, types their full name and selects **Sign and start**.

![Declaration page with a two-paragraph declaration, an I make this declaration tick box, a Full name box and a Sign and start button.](../images/learner-sign-a-quiz-declaration-03.png)

*As Aisha Khan: this quiz shows a declaration of its own.*

A quiz without its own wording shows the site's default declaration.

![Declaration page for Quiz with the default declaration, with the site's standard one-paragraph declaration outlined.](../images/learner-sign-a-quiz-declaration-08.png)

*As Aisha Khan: this quiz uses the site's standard declaration.*

## What administrators see

Administrators can read each signature, read-only, on the attempt's record in the Django admin.
The educator interface does not show it yet.

## Result

The next time any learner starts the quiz, a declaration page comes before the first question.
To turn the declaration off, remove both settings.

## What happens next

Learners sign before each attempt. See
[How to sign a quiz declaration](../learner/sign-a-quiz-declaration.md).

## Related pages

- [How to sign a quiz declaration](../learner/sign-a-quiz-declaration.md)
- [About quiz attempt records](../reference/about-quiz-attempt-records.md)
- [How to shuffle a quiz](shuffle-a-quiz.md)
- [About loading course content](../reference/about-loading-course-content.md)
- [Course author pages](index.md)
