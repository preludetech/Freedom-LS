---
flow: change-a-learners-deadlines
audience: educator
url_paths:
  - /educator/organisations/<id>/learner-courses/<id>
source_files:
  - freedom_ls/educator_interface/panels/learner/learner_course.py
  - freedom_ls/educator_interface/panels/learner/deadlines.py
  - freedom_ls/educator_interface/panels/learner/deadline_actions.py
  - freedom_ls/educator_interface/forms.py
  - freedom_ls/educator_interface/templates/educator_interface/data-table-cells/deadline_actions.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/deadline_extend.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/deadline_override.html
  - freedom_ls/educator_interface/templates/educator_interface/modal/deadline_revoke.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/deadline_extend_preview.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/deadline_now_after.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/deadline_override_fields.html
  - freedom_ls/educator_interface/templates/educator_interface/partials/deadline_value_inputs.html
  - freedom_ls/educator_interface/templates/educator_interface/quick_views/learner_course.html
  - freedom_ls/deadlines/actions.py
  - freedom_ls/deadlines/overrides.py
  - freedom_ls/deadlines/forms.py
  - freedom_ls/deadlines/shifts.py
  - freedom_ls/deadlines/consequences.py
  - freedom_ls/base_roles/roles.py
  - freedom_ls/learner_management/capabilities.py
  - freedom_ls/learner_management/queries.py
captured: 09a1da319
---

# How to change a learner's deadlines

Give one learner more time on a course, set them a different due date, or take an extension back.
This example signs in as Amara Okafor, an administrator at Your Brand, and changes Daniel Moyo's
deadlines on Route Driver Certificate.

## Who this is for

Educator.

## Who can do this

| Role | Can do this |
| --- | --- |
| Site admin | Yes |
| Organisation admin | Yes |
| Cohort admin | Yes, on learners in cohorts they hold |
| Cohort viewer | No |
| Organisation staff viewer | No |
| Organisation staff and roles viewer | No |
| Question bank viewer | No |
| Mark moderator | No |
| Content maintainer | No |

The table shows the standard roles. [About educator roles](../reference/about-educator-roles.md)
says what each role covers.
Nobody can change their own deadlines. Without the permission you can read the deadlines if your
role shows them, but you see no buttons. Ask someone who can
[give a staff role](give-a-staff-role.md) for one.

## Extend or set: which to choose

Both change one learner's deadline and leave every other learner's alone.

| | **Extend deadline** | **Set deadline** |
| --- | --- | --- |
| What it does | Adds days to the deadline the learner has now. | Replaces the deadline with the one you choose. |
| Choose it when | The learner needs more time, such as after an illness. | The learner works to a different date, or needs no deadline. |
| If the cohort's deadline changes later | The extra days are added to the new deadline. | The learner keeps the deadline you set. |
| Is the learner told? | Yes | No |
| How to undo it | **Revoke** the extension. | Choose **Inherit**. |

### What you can extend

| Choice | What moves |
| --- | --- |
| **Whole course** | The course's time limit and the deadline of every item the learner hasn't completed. Takes days, not a date. |
| **Time limit** | The last day the learner has to finish the course. |
| One topic or quiz | That item's deadline only. |

Extensions add up: two extensions of 7 days on one item move it by 14 days. If a missed deadline
closed an item or ended the learner's access to the course, extending it past today opens it
again.

### What you can set

| Choice | What the learner gets |
| --- | --- |
| **Inherit** | The cohort's deadline, or the course's own when the cohort has none. The dialog shows it under the item's name, such as **Inherited from the course: 40 days after registration**. |
| **Fixed date** | The date you pick. Leave the time empty for the end of the day, 23:59. The time limit takes no time. |
| **Days after registration** | That number of days from the day the learner registered. You can set a time here too. |
| **No deadline** | No due date for an item, or no time limit for the course. |

You can't give a deadline to an item that the course leaves without one. A completed course and an
earlier run can be read but not changed. On a retired course you can **Revoke** an extension, but not
extend or set a deadline.

**Reasons are optional.** Only staff who can change deadlines see them. They are kept in the
learner's history.

## Extend a deadline

1. Open the learner's course page (see [How to follow a learner's progress](follow-a-learners-progress.md)).

2. On the **Deadlines** card, find the item and select its **Extend deadline** button. The card
   lists each item with a deadline, then the course's time limit. **Set by** says where the
   deadline comes from: **Course default**, **Cohort** or **This learner**. The button at the top
   of the card starts with the whole course chosen instead.

   ![The Deadlines card for Daniel Moyo, with six deadlines. Extend deadline on the Loading the Van row is outlined.](../images/educator-change-a-learners-deadlines-02.png)

   *As Amara Okafor: Loading the Van is due on 5 Jan 2027, set by the course.*

   On a phone: each deadline is a card. **Extend deadline** sits at the bottom of the item's card.

   ![The deadlines on a phone, shown as cards. Extend deadline on the Loading the Van card is outlined.](../images/educator-change-a-learners-deadlines-02-phone.png)

   *As Amara Okafor, on a phone: each card shows the due date and where it comes from.*

3. In the dialog, under **Extend by**, choose **Number of days** and type the **Days to add**, or
   choose **New date** and pick the date. For the whole course, the dialog asks for days only. Add a
   **Reason** if you want one, then select **Extend deadline**. **Now** and **After**, above the
   buttons, show the deadline before and after the change. This example adds **7** days.

   ![The Extend deadline dialog: 7 days for Loading the Van, from 5 Jan 2027 to 12 Jan 2027. The Extend deadline button is outlined.](../images/educator-change-a-learners-deadlines-03.png)

   *As Amara Okafor: the dialog shows the new date before you save it.*

   On a phone: the dialog opens as a sheet from the bottom of the screen, with the button at the
   bottom right.

   ![The Extend deadline sheet on a phone, with 7 days added. The Extend deadline button is outlined.](../images/educator-change-a-learners-deadlines-03-phone.png)

   *As Amara Okafor, on a phone: the sheet holds the same fields as the dialog.*

4. Check the new date on the **Deadlines** card. **Moved** shows how many days the deadline has
   moved in total. The extension is also listed on the **Extensions** card below, with who gave
   it, when and why.

   ![The Deadlines card. The Loading the Van row, outlined, shows 12 Jan 2027 and moved by 7 days.](../images/educator-change-a-learners-deadlines-04.png)

   *As Amara Okafor: only Loading the Van has moved.*

You can also extend a deadline from the learner's **Courses** tab. Select the eye icon beside the
course, then **Extend deadline** in the quick view.

## Set a different deadline

5. On the **Deadlines** card, select **Set deadline** on the item's row.

   ![The Deadlines card. Set deadline on the Route Driver Assessment row is outlined.](../images/educator-change-a-learners-deadlines-05.png)

   *As Amara Okafor: Route Driver Assessment is due on 24 Jan 2027.*

   On a phone: **Set deadline** sits at the bottom of the item's card.

   ![The Route Driver Assessment card on a phone, with Set deadline outlined.](../images/educator-change-a-learners-deadlines-05-phone.png)

   *As Amara Okafor, on a phone: the two buttons sit side by side.*

6. Under **Current setting**, choose what the learner should have. The dialog then shows only
   the fields that choice needs. Fill them in and select **Set deadline**. This example chooses
   **Fixed date** and 29 January 2027, which gives Daniel Moyo until 23:59 that day.

   ![The Deadline override dialog. Fixed date is chosen with the date 29 January 2027. Set deadline is outlined.](../images/educator-change-a-learners-deadlines-06.png)

   *As Amara Okafor: the Inherited line shows what the learner has without a setting of their own.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The Deadline override sheet on a phone, with Fixed date chosen. Set deadline is outlined.](../images/educator-change-a-learners-deadlines-06-phone.png)

   *As Amara Okafor, on a phone: the button stays at the bottom while the sheet scrolls.*

7. Check the row on the **Deadlines** card. **Set by** now reads **This learner**. The learner is
   not told, so message them if they need to know.

   ![The Deadlines card. The Route Driver Assessment row, outlined, shows 29 Jan 2027, set by This learner.](../images/educator-change-a-learners-deadlines-07.png)

   *As Amara Okafor: the new date stands even if the cohort's date changes.*

## Take an extension back

8. On the **Extensions** card, select **Revoke** on the extension's row. The card lists every
   extension the learner has been given on this course.

   ![The Extensions card with one extension of 7 days on Loading the Van. Revoke is outlined.](../images/educator-change-a-learners-deadlines-08.png)

   *As Amara Okafor: the row shows who gave the extension, when and why.*

   On a phone: each extension is a card, with **Revoke** at the bottom.

   ![The Extensions card on a phone. Revoke, under the extension's details, is outlined.](../images/educator-change-a-learners-deadlines-08-phone.png)

   *As Amara Okafor, on a phone: the card holds the same details as the row.*

9. In the dialog, check the date under **After**, which the deadline goes back to, then select
   **Revoke**. The date may already have passed. The dialog then says the item becomes overdue.

   ![The revoke dialog: the deadline goes back from 12 Jan 2027 to 5 Jan 2027. The Revoke button is outlined.](../images/educator-change-a-learners-deadlines-09.png)

   *As Amara Okafor: the learner is told their deadline moved back.*

   On a phone: the dialog opens as a sheet from the bottom of the screen.

   ![The revoke sheet on a phone, with the Revoke button outlined.](../images/educator-change-a-learners-deadlines-09-phone.png)

   *As Amara Okafor, on a phone: the sheet holds the same text as the dialog.*

10. Check the **Extensions** card. The extension stays listed, marked **Revoked**, with who took it
    back and when.

    ![The Extensions card. The extension's row, outlined, is marked Revoked by Amara Okafor on 25 Dec 2026.](../images/educator-change-a-learners-deadlines-10.png)

    *As Amara Okafor: the record of the extension stays, but it no longer moves the deadline.*

## Result

The learner's **Deadlines** card shows the dates they now work to, and where each one comes from.
Each change is in the learner's history, with who made it and any reason.

## Related pages

- [How to set deadlines for a cohort](set-deadlines-for-a-cohort.md)
- [How to pause a learner's course](pause-a-learners-course.md)
- [How to read a learner's history](read-a-learners-history.md)
- [How to set a deadline policy](../admin/set-a-deadline-policy.md)
- [About educator roles](../reference/about-educator-roles.md)
