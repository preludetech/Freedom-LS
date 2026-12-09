---
name: reference-db-main-demodev-renamed-first-class
description: db_main is shared with the First Class LMS checkout; the old DemoDev site (pk 3, 127.0.0.1:8000, demodev@ superuser, demo content uuids) was renamed "First Class". A new DemoDev (pk 7, 127.0.0.1:8004) was built beside it; demodev@ cannot log in there
metadata:
  type: reference
---

Dec 9 2026, main worktree, db_main. Symptom: "Site matching query does not exist" for DemoDev.
Cause: /home/sheena/workspace/first_class/First-Class-LMS.git/main also uses db name `db_main`
(branch-derived, same Postgres port 6543); site pk 3 (old DemoDev, domain 127.0.0.1:8000, org slug
`demodev`, demodev@email.com pk 7, demodev_s1..s50) is now named "First Class". Caller said: do not
touch First Class.

Consequences:
- `create_demo_data` matches Site by DOMAIN, so it would find First Class and never make DemoDev.
- User.email is globally unique and the User manager is site-filtered per request: demodev@ (site 3)
  POSTs login on DemoDev fine (302, session set) but the next request is anonymous. A DemoDev user
  (control) stays logged in. Only moving pk 7's site fixes it (touches First Class: ask first).
- `content_save demo_content DemoDev` fails (IntegrityError duplicate pk): First Class holds
  canonical uuids (4 categories, application-form, topics...). Fix used: scratch copy with EVERY uuid
  remapped (427 uuids, 127 files), git-committed, then content_save <copy> DemoDev. Plain
  `content_save demo_content DemoDev` keeps failing on this DB while First Class holds those uuids.

Built: Site DemoDev pk 7 domain 127.0.0.1:8004 + ensure_demo_organisations, content from
scratchpad copy, then `qa_create_course_restart_scenario` succeeded (its admin lookup is global).
