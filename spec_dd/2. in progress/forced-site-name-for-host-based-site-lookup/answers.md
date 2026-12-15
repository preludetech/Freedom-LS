# Answers: forced-site-name-for-host-based-site-lookup

Asked by `/sdd:start` before the spec was written.

- Q: Should system check E001 fire whenever `DEBUG` is False, or only under `check --deploy`? → A: Whenever `DEBUG` is False (asked at the end of `/sdd:spec_from_idea`)
- Q: Should `SITE_CACHE` be cleared around every test, or only the new middleware tests? → A: Every test, through an autouse fixture in `freedom_ls/conftest.py` (asked at the end of `/sdd:spec_from_idea`)
- Q: Should `ForcedSiteHostMiddleware` be left out of the dev settings during tests? → A: No, it stays listed so login and admin tests run through the real middleware stack (asked at the end of `/sdd:spec_from_idea`)
