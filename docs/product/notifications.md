# Notifications

_Last updated: 2026-12-19_

## Summary

- Signed-in users get an in-app bell with an unread badge in the header, a panel of recent notifications, and a notification centre page.
- These events raise a notification today: a learner is registered for a course by someone else, staff restart a learner's course, a mark moderator's change flips a learner's quiz attempt between passed and failed, a [bulk action](./educator-interface.md) an educator started finishes in the background, a learner's deadline is approaching, due today or missed, staff pause the learner's course or extend a deadline, staff revoke an extension, and a paused course resumes. Educators can also be told about missed deadlines. A learner who pauses or resumes their own course is not notified, since they did it themselves. [Direct messages](./messaging.md) do not; the unread count on the header Messages button is their signal.
- The bell is **off by default**. Notifications are recorded either way.
- A project can add its own notification categories.
- Not built: email or any other delivery, preferences, pop-up alerts, retention, and backfill.

## The Bell and the Notification Centre

Every signed-in user, learner or educator, has a bell in the shared header. It carries a badge counting notifications that have arrived since they last looked. Opening it shows the most recent notifications and links to the notification centre, a full page with All and Unread filters where a user can mark notifications read or unread, one at a time or all at once. Following a notification takes the user to the thing it is about and marks it read. A user only ever sees their own notifications.

![](screenshots/notification_bell_panel.png)

## What Triggers a Notification

FLS never notifies someone about what they just did. A learner is notified when someone else registers them for a course, including when a [registration rule](./registration-rules.md) does it; a learner a rule reactivates after retracting them is not notified a second time. A learner is also notified when staff restart their course; a staff member restarting their own course is not. Self-registering and finishing a course notify nobody, because the learner is already looking at the result. The corresponding [webhooks](./webhooks.md) still fire in both cases. New [direct messages](./messaging.md) raise no notification; the unread count on the header Messages button signals them.

A learner is notified when a [mark moderator's change](./educator-interface.md) flips their quiz attempt between passed and failed; a change that leaves the verdict as it was notifies nobody, and repeated flips before the learner reads it stay one unread notification. It links to the quiz results and does not name the moderator, the question or the reason.

An educator whose bulk action ran in the background is notified when it finishes, with a summary of the result; following it opens the table the action was run from. An action that finishes within the request reports on screen instead, and a finished learner import raises no notification.

A learner is notified when a deadline is approaching, when it falls due today and when it has been missed. The approaching reminders go out a set number of days before the deadline, by default 7 and 1, and an administrator can change that, or turn the early reminders off, in the [deadline policy](./admin-interface.md). A reminder about one item whose deadline has a set time gives that time in the site's time zone, with the zone named. Each reminder is sent once per deadline; an extension or an ended pause that moves the date lets them be sent again. When the policy's notify-educators setting is on, the learner's educators also get one rolled-up "Missed deadlines" notification, linking to the cohort or course page. These are found by the scheduled housekeeping run, not at the instant a date passes, so a missed deadline is announced on the next run (see [deployment](./deployment.md)). A learner is also notified when staff pause their course, extend a deadline or revoke an extension, and when a paused course resumes, whether staff resumed it or its planned resume day has passed. The notification gives the new deadline where there is a single one, and never the reason staff gave. A learner who [pauses or resumes their own course](./learner-experience.md#deadlines) is not notified, because they did it themselves. Setting a different due date for a learner or a cohort notifies nobody.

## Turning It On and Extending It

The bell is hidden until a project sets `NOTIFICATIONS_ENABLED`. Notifications are recorded whether or not it is set, so a site that turns the bell on later shows the history it has built up. A project adds its own notification categories through the `NOTIFICATION_CATEGORIES` setting. Each category can optionally be given one of a fixed set of colours for the icon tile beside its notifications; without one the tile is neutral, as it is for the categories FLS ships.

## Not Built

- **Delivery beyond the bell.** There is no email notification. `NOTIFICATION_DELIVERY_BACKENDS` is the place a delivery channel will plug in, but none ships.
- **Preferences.** A user cannot choose which notifications they receive.
- **Pop-up alerts.** A new notification appears only in the bell and the centre.
- **Retention.** Every notification is kept indefinitely.
- **Backfill.** Nothing that happened before the feature existed produces a notification.
- **Deadline reminder extras.** Deadline reminders are in-app only: no email, digests, quiet hours or repeat reminders.

See the [roadmap](./roadmap.md#notification-system) for what else is missing.
