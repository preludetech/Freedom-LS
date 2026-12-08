There are a number of problems with the user manual docs. We need to fix the plugin and also fix the docs.

# docs/user_manual/educator/give-access-to-quiz-questions.md

## #70

This shows how to access the Educator interface. These steps will be repeated many times accross many manuals.
Rather keep things dry. Repeated flows can have their own manual files. Eg: navigate-to-educator-interface.md

## section: ## Check what you can see now

This can also be a seperate manual file. Eg: viewing-course-content.md

How to view course content. Then say if you dont have access to quizes you'll see [needs permission] button.

## Give the role

This is what this user flow is really about. We need to be clear that only certain users are able to configure the organisation roles.

There should probably be a user-flow that explains all the permissions available on an organisation, instead of having differnt files explaining them one at a time.

# General

- We need to give explanations of where the user is and what they are looking at, not just click here, click there.  Eg: "this page shows...", "here you can configure ...". Keep explanations concise and clear.

- For educator interface pages: Have a table near the top that lists out all roles, and whether they have access to the function or not.

- Generally speaking: Aim for DRY, loose coupling and cohesion when writing docs. Sometimes when writing documentation for humans it's ok to be not dry for clarity, but we dont want to repeat obvious stuff all over the place.
