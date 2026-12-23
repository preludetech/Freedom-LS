# Finding which roles can use a screen

`user-docs` reads this file through the `Permission sources guide` key. Given a manual page, say
which roles can use the screen or action it documents, and each role's limit. The answer fills the
page's roles table. Paths are from the project root.

1. **Capabilities.** Open the panel, action or section config the page's `source_files` name.
   Read its `capability` (an action or panel) or `view_capability` (a section). The value is a
   permission string such as `freedom_ls_learner_management.change_cohort`. A section config
   that derives from `OrganisationSectionConfig` and sets no `view_capability` shows to anyone
   who works with cohorts: `OrganisationSectionConfig.is_visible` asks whether the viewer holds
   `view_cohort` on the organisation or on any one of its cohorts (`can_on_any`).
2. **Which roles.** The roles whose `permissions` hold the capability, in `BASE_ROLES`
   (`freedom_ls/role_based_permissions/roles.py`). A site can change a standard role's
   permissions or add custom roles, so say in the page that the table shows the standard roles.
   The concept page for custom roles is `reference/about-custom-roles.md`.
3. **Limits.** Where a role covers is its `assignment_scope` plus the helpers that read it:
   - `freedom_ls/learner_management/capabilities.py`: `can` resolves a superuser, then a site
     grant, then an organisation grant, then a cohort grant on the cohort itself or on a cohort
     the learner belongs to. An organisation or cohort grant counts only while the person has an
     active staff membership of the organisation.
   - `freedom_ls/learner_management/queries.py`: `STAFF_ROLES` lists the roles the educator
     interface grants. `ORGANISATION_ROLES` lists those held on an organisation, and the rest
     are held on a cohort. `cohorts_visible_to` returns every cohort for a site or organisation
     grant and only the held cohorts for a cohort grant. `can_on_any` is true for an
     organisation grant or for a grant on at least one cohort.

   Write the limit this way:
   - A site grant (`site_admin`, `content_maintainer`) is `Yes`. `content_maintainer` holds no
     `view_cohort`, so a page about a cohort or learner is `No`, or `Yes, with another role that
     opens <screen>` when the role adds question detail to it.
   - An organisation grant is `Yes`, or `Yes, on its organisation` when the page shows
     organisation-wide data to people who hold other scopes.
   - A cohort grant is `Yes, on cohorts they hold`.
   - A role that only adds detail, such as Question bank viewer, is
     `Yes, with another role that opens <screen>`.
   - A role whose permissions do not hold the capability is `No`.
4. **Messaging.** Who can message a learner, who is offered to learners and who can read a
   learner's conversations come from `freedom_ls/messaging_policy/policy.py` and the messaging
   table of `reference/about-educator-roles.md`. `offered_roles_for` keeps only the roles that
   hold `view_learner`. Reading other people's conversations is the `view_conversation`
   permission.
5. **Rows, in order.** The table lists every role, in this order and with these names: **Site
   admin**, **Organisation admin**, **Cohort admin**, **Cohort viewer**, **Organisation staff
   viewer**, **Organisation staff and roles viewer**, **Question bank viewer**, **Mark
   moderator**, **Content maintainer**.
6. **Pages.** The concept page that explains the roles is `reference/about-educator-roles.md`,
   which links `reference/about-custom-roles.md`. The page that gives a role is
   `educator/give-a-staff-role.md`. A page's roles table links the concept page, and a page
   that tells the reader to ask for a role links the page that gives one.
7. **Who can give a role.** `grantable_roles` in `freedom_ls/learner_management/role_assignment.py`
   lists the roles a person may give. It checks the `assign_<role>` permission, such as
   `freedom_ls_role_based_permissions.assign_cohort_viewer`, on the organisation for an
   organisation role and on each cohort for a cohort role. Whether a role can open the **Staff**
   page, where roles are given, depends on `view_organisation_staff`. **Content maintainer** is given
   on the Django admin page in `freedom_ls/learner_management/admin.py`.
8. **Permission source files.** List each one, by full path, in the page's `source_files` when the
   table was read from it:
   - `freedom_ls/role_based_permissions/roles.py`
   - `freedom_ls/learner_management/capabilities.py`
   - `freedom_ls/learner_management/queries.py`
   - `freedom_ls/learner_management/role_assignment.py`
   - `freedom_ls/messaging_policy/policy.py`
