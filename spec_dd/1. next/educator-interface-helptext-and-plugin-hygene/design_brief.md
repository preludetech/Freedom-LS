# Design brief: the help widget

The help icon and its open state, for the panel framework's help widget
(`educator-interface-helptext-and-plugin-hygene-1-help-widget`) and its first use in the educator
interface (`educator-interface-helptext-and-plugin-hygene-5-educator-help-text`). Draw each screen
at a wide viewport and at a phone viewport, in the panel framework's reference theme. Follow
`brand-guidelines` for colour and type.

## What it must feel like

Quiet. Educators see many tables, and the icons must not add visual noise. The icon reads as "more
about this", not as a warning or an action. Help is optional reading; nothing an educator needs
before acting lives only inside it.

## The icon

- A small help icon beside the thing it explains, never inside a button or a link.
- Resting, hover, keyboard focus and open (pinned) states.
- Its tap target on a phone is at least 44px, without making the drawn icon bigger.

## The open help

- A bubble anchored to the icon, with a short paragraph of text. It must not cover the icon.
- Two ways open: a hover preview on a wide screen, and pinned after a click, tap or Enter. Show
  whether they look different.
- One bubble open at a time; a close affordance if the pinned state needs one.
- Long text on a phone: the bubble fits within the screen width; show where it sits when the icon
  is near the right edge.
- A bubble that explains several buttons: a bold name, an inert copy of the button, and one or two
  sentences, repeated per button. The button copies must not look clickable (no hover look, no
  pointer cursor).

## Screens and states

1. **Panel heading.** A panel title with the icon after it, closed and open. Example: the "Other
   educator conversations" panel on a learner's Messages tab.
2. **Data table column header.** A header with the icon, beside a sortable header so the sort control
   and the help stay distinct. Example: the Staff table's "Role actions" and "Staff member actions"
   headers, open, explaining "Deactivate role" and "Change cohorts" with inert copies of both
   buttons.
3. **Header-less actions column.** A column that today has no visible header (a learner's Cohorts
   panel with Remove and Move) given a short visible label plus the icon.
4. **Table as cards on a phone.** The Staff table rendered as cards: where the column help appears
   when there are no column headers.
5. **Action button.** A single button with help beside it, in a panel footer. Example: "Deactivate"
   on a learner's Account panel.
6. **Details row.** A label and value row with the icon beside the label.
7. **Scrolling table.** A column header help opened inside a horizontally scrolling table: the bubble
   is not clipped by the table.

## Not in this design

Animations or diagrams inside help, links inside the bubble, a help centre, guided tours, learner
interface help.
