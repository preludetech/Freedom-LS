---
name: reference-switcher-initials-qa-setup
description: Organisation-switcher initials QA (Dec 2026): Northside / Acme Corp Ltd / 123 / Logo Org via ensure_organisation + a single-org educator on "123" via qa_create_single_org_educator
metadata:
  type: reference
---

Empty branch DB -> `create_demo_data --yes` (DemoDev pk 3, demodev@ pk 7).
Orgs: `ensure_organisation(site, name)` from freedom_ls/organisations/utils.py in a shell script;
slugs northside, acme-corp-ltd, 123, logo-org. "123".initials is None (no letters).
Tiny logo: Pillow 8x8 PNG -> `org.logo.save("logo-org.png", ContentFile(bytes), save=True)`.
Educator: `qa_create_single_org_educator --site DemoDev --organisation-slug 123 --email solo.educator@example.com
--first-name Solo --last-name Educator --password testpass123` (verified email, terms+privacy consents,
not staff/superuser — educator interface is only @login_required, no is_staff needed).
Verified with test Client(HTTP_HOST="127.0.0.1:8000") login POST -> /educator/ -> /educator/organisations/123/dashboard 200.
If asked again, recreate the four orgs with an unsaved shell script.
