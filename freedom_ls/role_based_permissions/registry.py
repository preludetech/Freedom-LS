PERMISSIONS: dict[str, str] = {
    # =========================================================================
    # Django built-in model permissions (auto-created, already in auth_permission)
    # Uncomment as they are used in role assignments or permission checks.
    # =========================================================================
    # --- accounts app (label: freedom_ls_accounts) ---
    # "freedom_ls_accounts.view_user": "Can view user",
    # "freedom_ls_accounts.add_user": "Can add user",
    "freedom_ls_accounts.change_user": "Can change user",
    # "freedom_ls_accounts.delete_user": "Can delete user",
    # "freedom_ls_accounts.view_sitesignuppolicy": "Can view site signup policy",
    # "freedom_ls_accounts.add_sitesignuppolicy": "Can add site signup policy",
    # "freedom_ls_accounts.change_sitesignuppolicy": "Can change site signup policy",
    # "freedom_ls_accounts.delete_sitesignuppolicy": "Can delete site signup policy",
    # --- content_engine app (label: freedom_ls_content_engine) ---
    # "freedom_ls_content_engine.view_topic": "Can view topic",
    # "freedom_ls_content_engine.add_topic": "Can add topic",
    # "freedom_ls_content_engine.change_topic": "Can change topic",
    # "freedom_ls_content_engine.delete_topic": "Can delete topic",
    # "freedom_ls_content_engine.view_activity": "Can view activity",
    # "freedom_ls_content_engine.add_activity": "Can add activity",
    # "freedom_ls_content_engine.change_activity": "Can change activity",
    # "freedom_ls_content_engine.delete_activity": "Can delete activity",
    "freedom_ls_content_engine.view_course_questions": "Can view a course's quiz questions, options and correct answers",
    # "freedom_ls_content_engine.view_course": "Can view course",
    # "freedom_ls_content_engine.add_course": "Can add course",
    # "freedom_ls_content_engine.change_course": "Can change course",
    # "freedom_ls_content_engine.delete_course": "Can delete course",
    # "freedom_ls_form_engine.view_form": "Can view form",
    # "freedom_ls_form_engine.add_form": "Can add form",
    # "freedom_ls_form_engine.change_form": "Can change form",
    # "freedom_ls_form_engine.delete_form": "Can delete form",
    # "freedom_ls_form_engine.view_formcontent": "Can view form content",
    # "freedom_ls_form_engine.add_formcontent": "Can add form content",
    # "freedom_ls_form_engine.change_formcontent": "Can change form content",
    # "freedom_ls_form_engine.delete_formcontent": "Can delete form content",
    # "freedom_ls_content_engine.view_contentcollectionitem": "Can view content collection item",
    # "freedom_ls_content_engine.add_contentcollectionitem": "Can add content collection item",
    # "freedom_ls_content_engine.change_contentcollectionitem": "Can change content collection item",
    # "freedom_ls_content_engine.delete_contentcollectionitem": "Can delete content collection item",
    # "freedom_ls_form_engine.view_questionoption": "Can view question option",
    # "freedom_ls_form_engine.add_questionoption": "Can add question option",
    # "freedom_ls_form_engine.change_questionoption": "Can change question option",
    # "freedom_ls_form_engine.delete_questionoption": "Can delete question option",
    # "freedom_ls_content_engine.view_file": "Can view file",
    # "freedom_ls_content_engine.add_file": "Can add file",
    # "freedom_ls_content_engine.change_file": "Can change file",
    # "freedom_ls_content_engine.delete_file": "Can delete file",
    # --- organisations app (label: freedom_ls_organisations) ---
    # ACTIVE — used in role assignments
    "freedom_ls_organisations.view_organisation": "Can view organisation",
    "freedom_ls_organisations.change_organisation_settings": "Can change the organisation's settings",
    # --- learner_management app (label: freedom_ls_learner_management) ---
    # ACTIVE — used in educator_interface and role assignments
    "freedom_ls_learner_management.view_cohort": "Can view cohort",
    "freedom_ls_learner_management.add_cohort": "Can add cohort",
    "freedom_ls_learner_management.change_cohort": "Can change cohort",
    "freedom_ls_learner_management.delete_cohort": "Can delete cohort",
    "freedom_ls_learner_management.view_learner": "Can view learner",
    "freedom_ls_learner_management.add_learner": "Can add learner",
    "freedom_ls_learner_management.change_learner": "Can change learner",
    # "freedom_ls_learner_management.delete_learner": "Can delete learner",
    # "freedom_ls_learner_management.view_cohortmembership": "Can view cohort membership",
    "freedom_ls_learner_management.add_cohortmembership": "Can add cohort membership",
    # "freedom_ls_learner_management.change_cohortmembership": "Can change cohort membership",
    "freedom_ls_learner_management.delete_cohortmembership": "Can delete cohort membership",
    # "freedom_ls_learner_management.view_learnercourseregistration": "Can view learner course registration",
    "freedom_ls_learner_management.add_learnercourseregistration": "Can add learner course registration",
    "freedom_ls_learner_management.change_learnercourseregistration": "Can change learner course registration",
    # "freedom_ls_learner_management.delete_learnercourseregistration": "Can delete learner course registration",
    # "freedom_ls_learner_management.view_cohortcourseregistration": "Can view cohort course registration",
    "freedom_ls_learner_management.add_cohortcourseregistration": "Can add cohort course registration",
    "freedom_ls_learner_management.change_cohortcourseregistration": "Can change cohort course registration",
    # "freedom_ls_learner_management.delete_cohortcourseregistration": "Can delete cohort course registration",
    "freedom_ls_learner_management.view_staffmember": "Can view staff member",
    "freedom_ls_learner_management.add_staffmember": "Can add staff member",
    "freedom_ls_learner_management.change_staffmember": "Can change staff member",
    # "freedom_ls_learner_management.delete_staffmember": "Can delete staff member",
    "freedom_ls_learner_management.view_organisation_staff": "Can view the organisation's staff",
    "freedom_ls_learner_management.view_organisation_staff_roles": "Can view the organisation's staff and their roles",
    "freedom_ls_learner_management.bulk_manage_learners": "Can bulk manage learners",
    "freedom_ls_learner_management.download_cohort_report": "Can download cohort report",
    # --- comms app (label: freedom_ls_comms) ---
    "freedom_ls_comms.view_conversation": "Can view conversation",
    # --- role_based_permissions app (label: freedom_ls_role_based_permissions) ---
    # ACTIVE — used in the checked assignment utilities
    "freedom_ls_role_based_permissions.assign_site_admin": "Can grant or remove the site_admin role",
    "freedom_ls_role_based_permissions.assign_content_maintainer": "Can grant or remove the content_maintainer role",
    "freedom_ls_role_based_permissions.assign_organisation_admin": "Can grant or remove the organisation_admin role",
    "freedom_ls_role_based_permissions.assign_cohort_admin": "Can grant or remove the cohort_admin role",
    "freedom_ls_role_based_permissions.assign_cohort_viewer": "Can grant or remove the cohort_viewer role",
    "freedom_ls_role_based_permissions.assign_organisation_staff_viewer": "Can grant or remove the organisation_staff_viewer role",
    "freedom_ls_role_based_permissions.assign_organisation_staff_roles_viewer": "Can grant or remove the organisation_staff_roles_viewer role",
    "freedom_ls_role_based_permissions.assign_question_bank_viewer": "Can grant or remove the question_bank_viewer role",
    "freedom_ls_role_based_permissions.assign_mark_moderator": "Can assign the mark moderator role",
    # --- course_recommendations app (label: freedom_ls_course_recommendations) ---
    # "freedom_ls_course_recommendations.view_recommendedcourse": "Can view recommended course",
    # "freedom_ls_course_recommendations.add_recommendedcourse": "Can add recommended course",
    # "freedom_ls_course_recommendations.change_recommendedcourse": "Can change recommended course",
    # "freedom_ls_course_recommendations.delete_recommendedcourse": "Can delete recommended course",
    # --- learner_progress app (label: freedom_ls_learner_progress) ---
    "freedom_ls_form_engine.moderate_quiz_marks": "Can moderate the marks of a quiz attempt",
    "freedom_ls_deadlines.view_deadlines": "Can view learners' deadlines and pause state",
    "freedom_ls_deadlines.change_deadlines": "Can change learners' deadlines, extensions and pauses",
    # "freedom_ls_form_engine.view_formprogress": "Can view form progress",
    # "freedom_ls_form_engine.add_formprogress": "Can add form progress",
    # "freedom_ls_form_engine.change_formprogress": "Can change form progress",
    # "freedom_ls_form_engine.delete_formprogress": "Can delete form progress",
    # "freedom_ls_learner_progress.view_topicprogress": "Can view topic progress",
    # "freedom_ls_learner_progress.add_topicprogress": "Can add topic progress",
    # "freedom_ls_learner_progress.change_topicprogress": "Can change topic progress",
    # "freedom_ls_learner_progress.delete_topicprogress": "Can delete topic progress",
    # "freedom_ls_learner_progress.view_courseprogress": "Can view course progress",
    # "freedom_ls_learner_progress.add_courseprogress": "Can add course progress",
    # "freedom_ls_learner_progress.change_courseprogress": "Can change course progress",
    # "freedom_ls_learner_progress.delete_courseprogress": "Can delete course progress",
    # "freedom_ls_form_engine.view_questionanswer": "Can view question answer",
    # "freedom_ls_form_engine.add_questionanswer": "Can add question answer",
    # "freedom_ls_form_engine.change_questionanswer": "Can change question answer",
    # "freedom_ls_form_engine.delete_questionanswer": "Can delete question answer",
    # --- content_comments app (label: freedom_ls_content_comments) ---
    "freedom_ls_content_comments.triage_content_comments": "Can read, resolve and reopen every content comment on the site",
    # --- audit_log app (label: freedom_ls_audit_log) ---
    "freedom_ls_audit_log.view_auditlogentry": "Can view the audit log",
    # =========================================================================
    # Custom permissions (FUTURE — add via model Meta.permissions when needed)
    # These are for capabilities that don't map to standard CRUD operations.
    # =========================================================================
    #
    #   "freedom_ls_content_engine.publish_content": "Can publish/unpublish content"
    #   "freedom_ls_learner_management.manage_enrolment": "Can enrol and remove users"
    #   "freedom_ls_learner_progress.view_all_grades": "Can view all learner grades"
    #   "freedom_ls_learner_progress.manage_grades": "Can create, edit, and finalise grades"
    #   "freedom_ls_role_based_permissions.manage_roles": "Can assign roles within the site"
    #   "freedom_ls_role_based_permissions.view_reports": "Can view site-wide reports"
    #   "freedom_ls_role_based_permissions.manage_sites": "Can create and manage sites"
    #   "freedom_ls_role_based_permissions.view_audit_log": "Can view the system audit log"
}
