---
name: reference-admin-render-seed-command
description: qa_create_admin_render_seed: one-shot seed for the user-manual render-bug QA (formula-name user, pw-change learner, no-perm staff, active+revoked ApiKey, open+ended CoursePause, resendable+non-resendable OutboundEmail, CourseProgress completed on 3 days, messaging configs)
metadata:
  type: reference
---

Dec 2026, user-manual-bugs-render-2026-12-08-upstream. Fresh branch DB had demo users but ZERO
courses: run `content_save demo_content DemoDev` first (the seed needs demo course slugs).

`uv run python manage.py qa_create_admin_render_seed [--site-name DemoDev]`; test is dev_tooling
(`pytest -m dev_tooling .../test_qa_create_admin_render_seed.py`). Re-run replaces its own keys,
pauses and emails, so their PKS CHANGE per run; re-query before reporting. Progress rows keep pks
and are re-stamped relative to today in the site zone (DemoDev has no SiteTimeZoneConfig -> UTC).
"22:30 today" can be in the future when run before 22:30 - say so.

Admin conditions: OutboundEmail Resend shows only for status permanent_failure/dead_letter AND
scrubbed_at is None (resend_blocker in mail/admin.py). CoursePause Resume shows only when
pause.is_open(). Messaging mobile changelist test uses LearnerMessagingConfig.
Rolled-back Client checks of those detail pages need HTTP_HOST "127.0.0.1:8000" and
ALLOWED_HOSTS=["*"] (get_actions_detail calls Site.objects.get_current(request)); "testserver" raises
Site.DoesNotExist. Guardian object-permissions page: /admin/freedom_ls_organisations/organisation/<pk>/permissions/.
User admin is /admin/freedom_ls_accounts/user/ (not /admin/accounts/user/).

Webhook endpoint (added same run): `--webhook-only` seeds just an active WebhookEndpoint
("QA render send-test endpoint", https://example.invalid/hook) and returns before anything that
changes pks. Reused by description, never deleted. WebhookEndpoint has no owner, only site.
Send test page: /admin/freedom_ls_webhooks/webhookendpoint/<uuid>/send-test/. Use the flag when a
caller adds one record mid-run, to keep earlier pks stable.
