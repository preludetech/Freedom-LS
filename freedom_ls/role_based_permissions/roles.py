from freedom_ls.role_based_permissions.types import (
    SCOPE_OBJECT,
    SCOPE_SITE,
    SCOPE_SYSTEM,
    Role,
    SiteRolesConfig,
)

# V1: Only includes permissions that exist in code today.
# As features are built, add the relevant permissions from the
# commented lists below and create data migrations for them.

BASE_ROLES = SiteRolesConfig(
    {
        # --- Roles with currently-existing permissions ---
        "site_admin": Role(
            display_name="Site admin",
            assignment_scope=SCOPE_SITE,
            lti_role=None,  # FUTURE: assign LTI URI when LTI is implemented
            description="Full access to every organisation on this site.",
            permissions=frozenset(
                {
                    # Django built-in permissions
                    "freedom_ls_accounts.change_user",
                    "freedom_ls_organisations.view_organisation",
                    "freedom_ls_organisations.change_organisation_settings",
                    "freedom_ls_audit_log.view_auditlogentry",
                    "freedom_ls_content_comments.triage_content_comments",
                    "freedom_ls_comms.view_conversation",
                    "freedom_ls_learner_management.view_cohort",
                    "freedom_ls_learner_management.view_learner",
                    "freedom_ls_learner_management.add_cohort",
                    "freedom_ls_learner_management.change_cohort",
                    "freedom_ls_learner_management.delete_cohort",
                    "freedom_ls_learner_management.add_learner",
                    "freedom_ls_learner_management.change_learner",
                    "freedom_ls_learner_management.add_cohortmembership",
                    "freedom_ls_learner_management.delete_cohortmembership",
                    "freedom_ls_learner_management.add_cohortcourseregistration",
                    "freedom_ls_learner_management.change_cohortcourseregistration",
                    "freedom_ls_learner_management.add_learnercourseregistration",
                    "freedom_ls_learner_management.change_learnercourseregistration",
                    "freedom_ls_learner_management.view_staffmember",
                    "freedom_ls_learner_management.add_staffmember",
                    "freedom_ls_learner_management.change_staffmember",
                    # Custom permissions
                    "freedom_ls_learner_management.bulk_manage_learners",
                    "freedom_ls_learner_management.download_cohort_report",
                    "freedom_ls_deadlines.view_deadlines",
                    "freedom_ls_deadlines.change_deadlines",
                    "freedom_ls_role_based_permissions.assign_site_admin",
                    "freedom_ls_role_based_permissions.assign_content_maintainer",
                    "freedom_ls_role_based_permissions.assign_organisation_admin",
                    "freedom_ls_role_based_permissions.assign_cohort_admin",
                    "freedom_ls_role_based_permissions.assign_cohort_viewer",
                    "freedom_ls_learner_management.view_organisation_staff",
                    "freedom_ls_learner_management.view_organisation_staff_roles",
                    "freedom_ls_role_based_permissions.assign_organisation_staff_viewer",
                    "freedom_ls_role_based_permissions.assign_organisation_staff_roles_viewer",
                    "freedom_ls_role_based_permissions.assign_question_bank_viewer",
                    "freedom_ls_role_based_permissions.assign_mark_moderator",
                    # FUTURE: add freedom_ls_role_based_permissions.* custom permissions as site admin features are built
                }
            ),
        ),
        "cohort_admin": Role(
            display_name="Cohort admin",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,  # FUTURE: assign LTI URI when LTI is implemented
            description="Manages the learners and course registrations in their cohorts.",
            permissions=frozenset(
                {
                    # Django built-in permissions
                    # On a cohort this opens its History tab, where the
                    # admin reads the changes made to it, their own included.
                    "freedom_ls_audit_log.view_auditlogentry",
                    "freedom_ls_learner_management.view_cohort",
                    "freedom_ls_learner_management.view_learner",
                    "freedom_ls_learner_management.add_cohortmembership",
                    "freedom_ls_learner_management.delete_cohortmembership",
                    "freedom_ls_learner_management.add_cohortcourseregistration",
                    "freedom_ls_learner_management.change_cohortcourseregistration",
                    "freedom_ls_learner_management.add_learnercourseregistration",
                    "freedom_ls_learner_management.change_learnercourseregistration",
                    # Custom permissions
                    "freedom_ls_learner_management.download_cohort_report",
                    "freedom_ls_deadlines.view_deadlines",
                    "freedom_ls_deadlines.change_deadlines",
                    "freedom_ls_role_based_permissions.assign_cohort_admin",
                    "freedom_ls_role_based_permissions.assign_cohort_viewer",
                    # FUTURE: add course-level permissions as features are built
                }
            ),
        ),
        "cohort_viewer": Role(
            display_name="Cohort viewer",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,  # FUTURE: assign LTI URI when LTI is implemented
            description="Sees the learners and progress in their cohorts, and changes nothing.",
            permissions=frozenset(
                {
                    # Django built-in permissions
                    "freedom_ls_learner_management.view_cohort",
                    "freedom_ls_learner_management.view_learner",
                    # Custom permissions
                    "freedom_ls_learner_management.download_cohort_report",
                    "freedom_ls_deadlines.view_deadlines",
                    # FUTURE: add grading/analytics permissions as features are built
                }
            ),
        ),
        "organisation_admin": Role(
            display_name="Organisation admin",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="Manages learners, cohorts and members in this organisation.",
            permissions=frozenset(
                {
                    "freedom_ls_organisations.view_organisation",
                    "freedom_ls_organisations.change_organisation_settings",
                    "freedom_ls_audit_log.view_auditlogentry",
                    "freedom_ls_comms.view_conversation",
                    "freedom_ls_learner_management.view_cohort",
                    "freedom_ls_learner_management.view_learner",
                    "freedom_ls_learner_management.add_cohort",
                    "freedom_ls_learner_management.change_cohort",
                    "freedom_ls_learner_management.delete_cohort",
                    "freedom_ls_learner_management.add_learner",
                    "freedom_ls_learner_management.change_learner",
                    "freedom_ls_learner_management.add_cohortmembership",
                    "freedom_ls_learner_management.delete_cohortmembership",
                    "freedom_ls_learner_management.add_cohortcourseregistration",
                    "freedom_ls_learner_management.change_cohortcourseregistration",
                    "freedom_ls_learner_management.add_learnercourseregistration",
                    "freedom_ls_learner_management.change_learnercourseregistration",
                    "freedom_ls_learner_management.view_staffmember",
                    "freedom_ls_learner_management.add_staffmember",
                    "freedom_ls_learner_management.change_staffmember",
                    # Custom permissions
                    "freedom_ls_learner_management.bulk_manage_learners",
                    "freedom_ls_learner_management.download_cohort_report",
                    "freedom_ls_deadlines.view_deadlines",
                    "freedom_ls_deadlines.change_deadlines",
                    "freedom_ls_role_based_permissions.assign_organisation_admin",
                    "freedom_ls_role_based_permissions.assign_cohort_admin",
                    "freedom_ls_role_based_permissions.assign_cohort_viewer",
                    "freedom_ls_learner_management.view_organisation_staff",
                    "freedom_ls_learner_management.view_organisation_staff_roles",
                    "freedom_ls_role_based_permissions.assign_organisation_staff_viewer",
                    "freedom_ls_role_based_permissions.assign_organisation_staff_roles_viewer",
                    "freedom_ls_role_based_permissions.assign_question_bank_viewer",
                    "freedom_ls_role_based_permissions.assign_mark_moderator",
                }
            ),
        ),
        "organisation_staff_viewer": Role(
            display_name="Organisation staff viewer",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="Sees who is on the organisation's staff, and changes nothing.",
            permissions=frozenset(
                {"freedom_ls_learner_management.view_organisation_staff"}
            ),
        ),
        "organisation_staff_roles_viewer": Role(
            display_name="Organisation staff and roles viewer",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="Sees who is on the organisation's staff and the roles they hold, and changes nothing.",
            permissions=frozenset(
                {
                    "freedom_ls_learner_management.view_organisation_staff",
                    "freedom_ls_learner_management.view_organisation_staff_roles",
                }
            ),
        ),
        "question_bank_viewer": Role(
            display_name="Question bank viewer",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="May view a course's quiz questions, options and correct answers, in course previews, cohort reports and attempt reviews. Each view is logged.",
            permissions=frozenset({"freedom_ls_content_engine.view_course_questions"}),
        ),
        "content_maintainer": Role(
            display_name="Content maintainer",
            assignment_scope=SCOPE_SITE,
            lti_role=None,
            description="Reads and triages the comments on every course on the site, and opens any course and its previews, quiz questions included.",
            permissions=frozenset(
                {
                    "freedom_ls_content_comments.triage_content_comments",
                    "freedom_ls_content_engine.view_course_questions",
                    "freedom_ls_organisations.view_organisation",
                }
            ),
        ),
        "mark_moderator": Role(
            display_name="Mark moderator",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="May adjust the marks of quiz attempts, giving a reason that is kept in the audit log. Sees every learner and cohort in the organisation, and each question's correct answer.",
            permissions=frozenset(
                {
                    "freedom_ls_form_engine.moderate_quiz_marks",
                    "freedom_ls_content_engine.view_course_questions",
                    "freedom_ls_learner_management.view_cohort",
                    "freedom_ls_learner_management.view_learner",
                }
            ),
        ),
        # --- Placeholder roles (no permissions exist yet) ---
        # These roles are defined for completeness but have empty permission
        # sets until the relevant features are built.
        "system_admin": Role(
            display_name="System Administrator",
            assignment_scope=SCOPE_SYSTEM,
            lti_role=None,
            description="Full platform access.",
            permissions=frozenset(),
            # FUTURE: freedom_ls_role_based_permissions.manage_sites, freedom_ls_role_based_permissions.manage_users,
            # freedom_ls_role_based_permissions.manage_settings, freedom_ls_role_based_permissions.view_audit_log
        ),
        "learner": Role(
            display_name="Learner",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="Standard learner role.",
            permissions=frozenset(),
            # FUTURE: freedom_ls_content_engine.view_course, freedom_ls_content_engine.submit_work,
            # freedom_ls_content_engine.view_own_grades
        ),
        "observer": Role(
            display_name="Observer",
            assignment_scope=SCOPE_OBJECT,
            lti_role=None,
            description="Read-only access for parents or mentors.",
            permissions=frozenset(),
            # FUTURE: freedom_ls_content_engine.view_course
        ),
    }
)
