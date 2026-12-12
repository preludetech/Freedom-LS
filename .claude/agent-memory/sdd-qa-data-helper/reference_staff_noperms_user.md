---
name: staff no-perms user
description: qa.staff.noperms@email.com (Stan Staff) -- is_staff only, no groups/perms/grants/StaffMember, verified email; idempotent script
type: reference
---
Script: `qa_staff_noperms_user_script.py` (pipe to `manage.py shell`). Creates via UserFactory or
resets an existing row (site DemoDev 127.0.0.1:8000, name, flags, password=email), clears groups,
user_permissions, System/Site/Object role assignments, StaffMember rows, guardian
UserObjectPermission, and update_or_create's a verified primary EmailAddress.
2026-12-12 (better-error-messages, used for a 403 error-page QA test): created pk 84, DemoDev site pk 3.
User.email is globally unique (not per site), so look up by email alone.
