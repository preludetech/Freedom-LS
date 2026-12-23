"""Signals sent by the content_engine app."""

from __future__ import annotations

from django.dispatch import Signal

# Sent once per load, after every collection's children are written and inside
# the load's transaction, with `site`, `created` (the ContentCollectionItem rows
# this load made), `written` (every row it touched, created ones included) and
# `moved` (a MovedChild for each child the load moved off a row it left behind
# in one of the courses or parts it loaded, whose course placement due dates have
# already followed it). A receiver that raises rolls the load back.
collection_items_synced = Signal()

# Sent inside the load's transaction each time a load deletes a course's placement of a
# part the course now lists under reference:, with `site`, `course` and `part`. The
# placement row is already gone, so the course's learning path no longer holds the part.
# A receiver that deletes rows returns what Django's delete() returns per model, a
# mapping of model label to rows deleted, and content_save adds it to the counts it
# reports. A receiver that raises rolls the load back.
part_placement_removed = Signal()

# Sent inside the load's transaction, once per course whose content tree had a
# child or part retired or un-retired by the load, with `site` and `course`.
# A receiver that raises rolls the load back.
course_retirement_changed = Signal()

# Sent once per content repo save, after its outcome is written: when the task ends,
# succeeded or failed, and when a stalled save is closed as failed. Sent with `save`,
# read back from the database with its content repo and requester. The content itself
# is already committed or rolled back, so a receiver that raises undoes neither.
content_repo_save_finished = Signal()

# Sent with `save` and `user` each time the admin shows a signed-in user a content repo
# save that has finished, so it repeats for as long as the save is listed. The user need
# not be the one who started it.
content_repo_save_outcome_seen = Signal()
