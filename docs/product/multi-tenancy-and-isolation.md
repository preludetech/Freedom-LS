# Multi-tenancy and isolation

One installation serves several sites (domains, through Django's sites framework) from one PostgreSQL database and schema. Isolation is enforced by the application, not the database, so a deployment that needs physical separation runs one installation per tenant.

## How isolation works

During a request, `SiteAwareManager` filters queries on site-aware models to the site of the request's host, and saving a new record assigns that site. This covers anonymous visitors too: public catalogue pages, the sitemap, `robots.txt` and structured data carry only the requesting site's content and domain. The base classes are in `freedom_ls/site_aware_models/`; a model is isolated only if it builds on them. `_base_manager` skips the filter, so code that uses it filters by site itself.

User accounts are site-scoped, but `User.email` (`freedom_ls/accounts/models.py`) is unique across the installation: one address cannot have an account on two sites.

Each API key belongs to one site. A request with it on another site's domain, or on an unknown one, is refused.

**Without a request** (management command, scheduled job, queue worker) there is no filter: queries see every site's rows and must filter explicitly. This lets a command load content or run maintenance across sites. New records need `site` set by hand.

Naming a tenant without a request is different. `get_cached_site` raises `SiteResolutionError` unless `FORCE_SITE_NAME` is set, because a guessed site would send mail under the wrong branding.

`FORCE_SITE_NAME` pins FLS's own pages, and tests, to one site instead of resolving by host. Outside development, the admin and the sign-in, sign-up and password-reset pages still resolve by host, so the pinned site's domain must match the host served. Development settings make every page follow the pin (`ForcedSiteHostMiddleware`, which a system check refuses with `DEBUG` off), so manual testing under a pin cannot find host-based isolation bugs.

Signup policy, webhook endpoints and secrets, the time zone for due dates (`SiteTimeZoneConfig`), and whether public profiles are on and what they are called (`SitePublicProfileConfig`) are per site.

Django groups are not site-scoped here: a site-aware equivalent is commented out in `freedom_ls/accounts/models.py`, and permissions are granted per user.

## Organisations

An organisation groups cohorts and course registrations within a site. Every cohort and registration belongs to exactly one. **It is not a security or isolation boundary:** organisations share the site's course library, pages, domain and theme, and groups that need data isolation need separate sites.

Each site gets a default organisation automatically, named after the site when created (a later site rename does not rename it). Names are unique within a site. Organisations cannot be deleted, merged or nested, and have no domain or theme of their own; name and logo set them apart, including on the cohort report cover.

A person joins an organisation as a `Learner`, independent of any cohort or registration, and can be a learner of several on one site with one account. Each organisation sees only its own association. Deactivating a learner withdraws access to courses held through that organisation and keeps registrations and progress. Staff access is in [educator interface authorisation](./security-and-data-handling.md#educator-interface-authorisation).

### Course ownership and sharing

A course's content file may name owning organisations, and each owner may share it with others. The query rules are the `*_expression` functions in `freedom_ls/learner_management/queries.py`.

- **No owner:** open to the whole site.
- **Audience:** an owned course is seen and opened only by active learners of its owners, unless its audience is public. This also gates course interest and applications. A registered learner keeps access while the learner record they registered through is active.
- **Registration:** an organisation can hold a registration on a course that is unowned, public, its own or shared with it.
- **Educators:** they list, preview and register people on unowned, owned and shared courses. Apart from the site roles below, a public course of another organisation is not available to them without a share. If their organisation already holds registrations on a course that is unavailable to it, the course stays listed for those, with no content preview and no new registrations.
- **Sharing** gives the other organisation's educators the owners' use of the course, and the registrations they make skip the course's price and application step. Comments on the course's content are visible across every organisation that can preview it. For learners, sharing only makes the course registerable through the other organisation.
- **Site roles:** from inside any organisation, a [content maintainer](../user_manual/reference/about-educator-roles.md) or a site admin opens and previews every course on the site and reads every organisation's comments on course content. Site admin alone does not open quiz previews or the text of comments on quizzes ([quiz question detail](./security-and-data-handling.md#quiz-question-detail)). Reaching a course this way gives no right to register anyone on it. Content maintainer alone shows no cohorts or learners, and neither role reaches another site.

Recommendations are stored per user, not per organisation. Registration rules belong to one organisation.
