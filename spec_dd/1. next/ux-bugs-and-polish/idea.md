
# docs/user_manual/images/author-set-a-quiz-pass-mark-03.png
Just say it's complete, you dont need a big wordy explanation
Use a success color since it was sucessfully completed


# docs/user_manual/images/educator-follow-a-learners-progress-07-phone.png
Date text too big. Maybe this would look better as key:value pairs, vertically stacked.
Eg: Progress: 57%
    Quizzes passed: ...



# docs/user_manual/images/educator-give-a-staff-role-02.png
The "no attempts left" explanation is repetitive. Can't we include the explanation in the chip. Eg:

- current: `(No attempts left) No attempts left at Capped Quiz`
- rather: `(No attempts left: Capped Quiz)`


# /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/images/educator-moderate-a-quiz-mark-04.png
The "eye" next to marked incorrect should use a different icon, even though it popens the"quick view" panel, it has the same icon as other quick view things on the same page. What is it's purpose?

# /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/images/educator-give-extra-quiz-attempts-09.png
The top section with the progress, items completed etc looks untidy. Can we try a different layout?

# /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/images/educator-give-extra-quiz-attempts-09-phone.png
No need to say "3 left" We can count. 1 of 4 used is clear on its own

# /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/images/educator-give-access-to-quiz-questions-06.png
Can we change how roles look. Maybe better:

Have 2 columns, one for "organisation roles" one for Cohort roles

Organisation Roles cell:
```
- Organisation admin [x]  (minimal deactivate button)
- Question bank viewer [x]
```

Cohort roles cell (possibly change this)

```
- Cohort name
  viewer  [x] [pencil/edit]
- cohort name 2
  ...
```

We just want a nice layout.

# images/learner-create-an-account-07.png
The border around the organisation logo is too thick. Make it thinner
![alt text](image.png)


# /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/images/author-set-a-quiz-pass-mark-01.png
Say "quiz failed" not "not passed". Dont treat people like they are fragile. Just tell them.

# Alerts/callouts/admonitions

eg
- author-show-incorrect-answers-after-a-quiz-02.png
- /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/images/reference-about-sign-in-and-passwords-02.png
- /home/sheena/workspace/lms/freedom-ls-worktrees/main/docs/user_manual/full_page/learner-create-an-account-step-04-full-page.png : in this one we have a toast message, looks good

We have a number of different ways that we show callouts to learners.

Learning content has it's own way. That is out of scope here. Learning content widgets and learner interface design are different things!

In the learner interface: We need clean and tidy widgets that show up looking good and clear. Sometimes icons are helpful, sometimes they just make things ugly. Colors and clean lines help. Use toasts/messages where appropriate.

Make some rules to follow about when to use each type of thing. Eg: Sometimes we might want a big icon center top and then just regular text
Sometimes we want a level icon on the left.

docs/user_manual/learner/leave-a-timed-quiz.md: The callout here is ugly. We need to show this better. Maybe something like:

```
Automatically exits after {time}
{Explanation}
```
Or maybe we just have specific values like:

questions: x
pages: x
pass mark:
... other settings

docs/user_manual/learner/retake-a-quiz.md
The "no attempts left" callout is ugly


docs/user_manual/learner/stay-active-on-a-timed-page.md
The "you were signed out because..." callout would be better as a toast message
![alt text](image-3.png)

The "no activity" message too
![alt text](image-4.png)

docs/user_manual/author/set-a-quiz-time-limit.md ugly

docs/user_manual/author/set-a-quiz-time-limit.md the "5 minutes left" is ugly. Maybe a toast would be better

docs/user_manual/author/set-an-inactivity-rule.md
![alt text](image-6.png)
The needs activity message looks like it's a subtitle. No. This is the wrong place for it.

Dont randomly mix and match how learners are shown information. We need to be intentional and consistent. Content looks like content, system information looks like system information

When building learner facing stuff dont just throw things randomly onto the page! It is CRITICAL that we CARE DEEPLY about the learner experience. So no random shit!


# minimum learning time expectation looks bad
docs/user_manual/learner/meet-a-minimum-learning-time.md


When looking at a topic:

![alt text](image-1.png)
Just put the time next to the next button. We dont need a long sentence to explain

```
-------
    Time left MM:SS [Next->]
```


# docs/user_manual/learner/reset-a-password.md

The set new password screen has a lot of big bulletpoints, but people dont see this when they make a new account. We need to be consistent.

![alt text](image-2.png)

This is ugly.

# blank button?

docs/user_manual/author/limit-quiz-attempts.md
The retry quiz button should still be readable, it is disabled. Not illegable!
![alt text](image-5.png)

A "greyed out" button is a disabled button. Not a useless rectangle that looks like a bug.
