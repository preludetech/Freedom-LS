> This idea has been cut into 2 specs. Their order, dependencies, the decisions already taken and
> the assumptions are in the "Bugs noticed while onboarding" section of `spec_dd/1. next/roadmap.md`. Start there.
> The text below is the original brief and is kept as written.

# Educator interface

## Organisation courses page:
/educator/organisations/{slug}/courses

- Hide retired courses by default
- allow search by course name

## Learner page/overview

"registrations panel" doesn't allow us to register a learner for a course.
If it does the same as the learner courses tab then remove it, if it does something different then it needs to be clear what it is for

## Add staff member

We have to use radio buttons to select which roles to give a new staff member, but these roles are not mutually exclusive.

Also, when editing a role, it's strange. We should have a different widget, radio is not appropriate.

We also need a better way of showing cohort roles.

This might need a mockup or diagram, your design choices on this have been poor.


# Course player

When we navigate in the course player then the whole page looks to be refreshed (instead of specific parts being reloaded using htmx). This is slow when we have large table of contents.

Also when we press "next" to navigate forward, there is a delay before anything happens, this is bad. The user needs feedback. The button should show that it is busy.
