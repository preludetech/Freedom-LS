# App Structure

This file is the authoritative picture of inter-app dependencies in this project. It is **generated** by running `/app_map`.

Treat it as the source of truth for what cross-app imports are allowed. Any implementation plan that introduces a new cross-app edge should be called out and approved before code is written.

- **Solid arrows** — runtime imports (one app imports from another outside of tests) and model relations by string label or to the user model.
- **Dashed arrows** — test-only imports (cross-app fixtures or helpers).
- **No arrow** — no import relationship; treat these apps as independent.

Regenerate this file whenever the graph changes: `/app_map`.

```mermaid
flowchart TB
    accounts
    api
    api_admin
    audit_log
    base
    base_roles
    blog
    comms
    content_base
    content_comments
    content_engine
    content_engine_integration
    course_access
    course_applications
    course_interest
    course_recommendations
    deadlines
    deployment
    dev_tools
    educator_interface
    form_engine
    google_tag
    health
    hr_attributes
    icons
    learner_interface
    learner_management
    learner_progress
    mail
    markdown_rendering
    messaging_policy
    meta_pixel
    organisations
    public_profiles
    qa_helpers
    referral_tracking
    registration_rules
    reports
    revision
    role_based_permissions
    site_aware_models
    tiktok_pixel
    webhooks
    xapi_learning_record_store
    accounts --> api
    accounts --> base
    accounts --> mail
    accounts --> markdown_rendering
    accounts --> site_aware_models
    accounts --> webhooks
    api --> base
    api --> site_aware_models
    api_admin --> api
    api_admin --> audit_log
    api_admin --> base
    api_admin --> site_aware_models
    audit_log --> accounts
    audit_log --> base
    audit_log --> organisations
    audit_log --> site_aware_models
    base_roles --> role_based_permissions
    blog --> base
    blog --> content_engine
    comms --> accounts
    comms --> base
    comms --> site_aware_models
    content_base --> markdown_rendering
    content_base --> site_aware_models
    content_comments --> accounts
    content_comments --> audit_log
    content_comments --> base
    content_comments --> content_engine
    content_comments --> form_engine
    content_comments --> organisations
    content_comments --> site_aware_models
    content_engine --> accounts
    content_engine --> base
    content_engine --> content_base
    content_engine --> form_engine
    content_engine --> icons
    content_engine --> markdown_rendering
    content_engine --> organisations
    content_engine --> site_aware_models
    content_engine_integration --> accounts
    content_engine_integration --> audit_log
    content_engine_integration --> base
    content_engine_integration --> comms
    content_engine_integration --> content_engine
    course_access --> accounts
    course_access --> base
    course_access --> content_engine
    course_access --> deadlines
    course_access --> learner_management
    course_access --> learner_progress
    course_applications --> accounts
    course_applications --> api
    course_applications --> audit_log
    course_applications --> base
    course_applications --> content_engine
    course_applications --> course_access
    course_applications --> form_engine
    course_applications --> learner_management
    course_applications --> mail
    course_applications --> organisations
    course_applications --> referral_tracking
    course_applications --> site_aware_models
    course_interest --> accounts
    course_interest --> api
    course_interest --> base
    course_interest --> content_engine
    course_interest --> course_access
    course_interest --> referral_tracking
    course_interest --> site_aware_models
    course_recommendations --> accounts
    course_recommendations --> content_engine
    course_recommendations --> learner_management
    course_recommendations --> site_aware_models
    deadlines --> accounts
    deadlines --> audit_log
    deadlines --> base
    deadlines --> comms
    deadlines --> content_base
    deadlines --> content_engine
    deadlines --> learner_management
    deadlines --> learner_progress
    deadlines --> organisations
    deadlines --> site_aware_models
    deployment --> base
    deployment --> content_engine
    deployment --> deadlines
    deployment --> form_engine
    deployment --> learner_interface
    deployment --> learner_management
    deployment --> mail
    deployment --> organisations
    deployment --> referral_tracking
    deployment --> reports
    dev_tools --> accounts
    dev_tools --> base
    dev_tools --> content_engine
    dev_tools --> form_engine
    dev_tools --> learner_management
    dev_tools --> learner_progress
    dev_tools --> organisations
    educator_interface --> accounts
    educator_interface --> audit_log
    educator_interface --> base
    educator_interface --> comms
    educator_interface --> content_comments
    educator_interface --> content_engine
    educator_interface --> deadlines
    educator_interface --> form_engine
    educator_interface --> learner_management
    educator_interface --> learner_progress
    educator_interface --> organisations
    educator_interface --> reports
    educator_interface --> role_based_permissions
    educator_interface --> site_aware_models
    form_engine --> accounts
    form_engine --> base
    form_engine --> content_base
    form_engine --> markdown_rendering
    form_engine --> site_aware_models
    google_tag --> base
    health --> base
    hr_attributes --> accounts
    hr_attributes --> educator_interface
    hr_attributes --> learner_management
    hr_attributes --> organisations
    hr_attributes --> site_aware_models
    learner_interface --> accounts
    learner_interface --> base
    learner_interface --> comms
    learner_interface --> content_base
    learner_interface --> content_engine
    learner_interface --> course_access
    learner_interface --> course_interest
    learner_interface --> course_recommendations
    learner_interface --> deadlines
    learner_interface --> form_engine
    learner_interface --> learner_management
    learner_interface --> learner_progress
    learner_interface --> organisations
    learner_interface --> referral_tracking
    learner_interface --> revision
    learner_interface --> site_aware_models
    learner_interface --> webhooks
    learner_management --> accounts
    learner_management --> api
    learner_management --> audit_log
    learner_management --> base
    learner_management --> content_engine
    learner_management --> organisations
    learner_management --> role_based_permissions
    learner_management --> site_aware_models
    learner_management --> webhooks
    learner_progress --> accounts
    learner_progress --> api
    learner_progress --> audit_log
    learner_progress --> base
    learner_progress --> comms
    learner_progress --> content_base
    learner_progress --> content_engine
    learner_progress --> form_engine
    learner_progress --> learner_management
    learner_progress --> markdown_rendering
    learner_progress --> site_aware_models
    learner_progress --> webhooks
    mail --> base
    markdown_rendering --> base
    messaging_policy --> accounts
    messaging_policy --> audit_log
    messaging_policy --> base
    messaging_policy --> comms
    messaging_policy --> educator_interface
    messaging_policy --> learner_management
    messaging_policy --> organisations
    messaging_policy --> role_based_permissions
    messaging_policy --> site_aware_models
    meta_pixel --> base
    organisations --> base
    organisations --> site_aware_models
    public_profiles --> accounts
    public_profiles --> base
    public_profiles --> learner_management
    public_profiles --> site_aware_models
    qa_helpers --> accounts
    qa_helpers --> audit_log
    qa_helpers --> base
    qa_helpers --> comms
    qa_helpers --> content_base
    qa_helpers --> content_comments
    qa_helpers --> content_engine
    qa_helpers --> course_applications
    qa_helpers --> course_recommendations
    qa_helpers --> deadlines
    qa_helpers --> dev_tools
    qa_helpers --> form_engine
    qa_helpers --> learner_interface
    qa_helpers --> learner_management
    qa_helpers --> learner_progress
    qa_helpers --> messaging_policy
    qa_helpers --> organisations
    qa_helpers --> public_profiles
    qa_helpers --> reports
    qa_helpers --> role_based_permissions
    qa_helpers --> site_aware_models
    qa_helpers --> webhooks
    referral_tracking --> accounts
    referral_tracking --> api
    referral_tracking --> base
    referral_tracking --> site_aware_models
    registration_rules --> accounts
    registration_rules --> audit_log
    registration_rules --> base
    registration_rules --> content_engine
    registration_rules --> course_recommendations
    registration_rules --> hr_attributes
    registration_rules --> learner_management
    registration_rules --> learner_progress
    registration_rules --> organisations
    registration_rules --> site_aware_models
    reports --> accounts
    reports --> audit_log
    reports --> base
    reports --> content_engine
    reports --> form_engine
    reports --> learner_management
    reports --> learner_progress
    reports --> organisations
    reports --> site_aware_models
    revision --> accounts
    revision --> base
    revision --> content_engine
    revision --> form_engine
    revision --> learner_progress
    revision --> site_aware_models
    role_based_permissions --> accounts
    role_based_permissions --> audit_log
    role_based_permissions --> base
    role_based_permissions --> organisations
    role_based_permissions --> site_aware_models
    site_aware_models --> base
    tiktok_pixel --> base
    webhooks --> base
    webhooks --> site_aware_models
    accounts -.-> audit_log
    accounts -.-> icons
    accounts -.-> organisations
    api_admin -.-> accounts
    base -.-> accounts
    base -.-> content_engine
    base -.-> learner_management
    base -.-> organisations
    base -.-> role_based_permissions
    comms -.-> content_engine
    comms -.-> learner_management
    comms -.-> organisations
    comms -.-> role_based_permissions
    course_access -.-> course_applications
    course_applications -.-> learner_progress
    course_interest -.-> learner_management
    deployment -.-> accounts
    dev_tools -.-> course_applications
    dev_tools -.-> registration_rules
    educator_interface -.-> course_interest
    google_tag -.-> accounts
    google_tag -.-> content_engine
    google_tag -.-> learner_management
    hr_attributes -.-> audit_log
    learner_interface -.-> course_applications
    learner_interface -.-> markdown_rendering
    mail -.-> accounts
    mail -.-> deployment
    markdown_rendering -.-> content_engine
    meta_pixel -.-> accounts
    meta_pixel -.-> content_engine
    meta_pixel -.-> learner_management
    organisations -.-> accounts
    organisations -.-> role_based_permissions
    qa_helpers -.-> educator_interface
    referral_tracking -.-> audit_log
    registration_rules -.-> comms
    registration_rules -.-> webhooks
    reports -.-> role_based_permissions
    role_based_permissions -.-> learner_management
    site_aware_models -.-> accounts
    site_aware_models -.-> audit_log
    site_aware_models -.-> content_engine
    site_aware_models -.-> learner_management
    site_aware_models -.-> learner_progress
    site_aware_models -.-> organisations
    tiktok_pixel -.-> accounts
    tiktok_pixel -.-> content_engine
    tiktok_pixel -.-> learner_management
    webhooks -.-> accounts
    webhooks -.-> audit_log
```

## Dependency table

| App | Runtime deps | Test-only deps |
| --- | --- | --- |
| accounts | api, base, mail, markdown_rendering, site_aware_models, webhooks | audit_log, icons, organisations |
| api | base, site_aware_models | — |
| api_admin | api, audit_log, base, site_aware_models | accounts |
| audit_log | accounts, base, organisations, site_aware_models | — |
| base | — | accounts, content_engine, learner_management, organisations, role_based_permissions |
| base_roles | role_based_permissions | — |
| blog | base, content_engine | — |
| comms | accounts, base, site_aware_models | content_engine, learner_management, organisations, role_based_permissions |
| content_base | markdown_rendering, site_aware_models | — |
| content_comments | accounts, audit_log, base, content_engine, form_engine, organisations, site_aware_models | — |
| content_engine | accounts, base, content_base, form_engine, icons, markdown_rendering, organisations, site_aware_models | — |
| content_engine_integration | accounts, audit_log, base, comms, content_engine | — |
| course_access | accounts, base, content_engine, deadlines, learner_management, learner_progress | course_applications |
| course_applications | accounts, api, audit_log, base, content_engine, course_access, form_engine, learner_management, mail, organisations, referral_tracking, site_aware_models | learner_progress |
| course_interest | accounts, api, base, content_engine, course_access, referral_tracking, site_aware_models | learner_management |
| course_recommendations | accounts, content_engine, learner_management, site_aware_models | — |
| deadlines | accounts, audit_log, base, comms, content_base, content_engine, learner_management, learner_progress, organisations, site_aware_models | — |
| deployment | base, content_engine, deadlines, form_engine, learner_interface, learner_management, mail, organisations, referral_tracking, reports | accounts |
| dev_tools | accounts, base, content_engine, form_engine, learner_management, learner_progress, organisations | course_applications, registration_rules |
| educator_interface | accounts, audit_log, base, comms, content_comments, content_engine, deadlines, form_engine, learner_management, learner_progress, organisations, reports, role_based_permissions, site_aware_models | course_interest |
| form_engine | accounts, base, content_base, markdown_rendering, site_aware_models | — |
| google_tag | base | accounts, content_engine, learner_management |
| health | base | — |
| hr_attributes | accounts, educator_interface, learner_management, organisations, site_aware_models | audit_log |
| icons | — | — |
| learner_interface | accounts, base, comms, content_base, content_engine, course_access, course_interest, course_recommendations, deadlines, form_engine, learner_management, learner_progress, organisations, referral_tracking, revision, site_aware_models, webhooks | course_applications, markdown_rendering |
| learner_management | accounts, api, audit_log, base, content_engine, organisations, role_based_permissions, site_aware_models, webhooks | — |
| learner_progress | accounts, api, audit_log, base, comms, content_base, content_engine, form_engine, learner_management, markdown_rendering, site_aware_models, webhooks | — |
| mail | base | accounts, deployment |
| markdown_rendering | base | content_engine |
| messaging_policy | accounts, audit_log, base, comms, educator_interface, learner_management, organisations, role_based_permissions, site_aware_models | — |
| meta_pixel | base | accounts, content_engine, learner_management |
| organisations | base, site_aware_models | accounts, role_based_permissions |
| public_profiles | accounts, base, learner_management, site_aware_models | — |
| qa_helpers | accounts, audit_log, base, comms, content_base, content_comments, content_engine, course_applications, course_recommendations, deadlines, dev_tools, form_engine, learner_interface, learner_management, learner_progress, messaging_policy, organisations, public_profiles, reports, role_based_permissions, site_aware_models, webhooks | educator_interface |
| referral_tracking | accounts, api, base, site_aware_models | audit_log |
| registration_rules | accounts, audit_log, base, content_engine, course_recommendations, hr_attributes, learner_management, learner_progress, organisations, site_aware_models | comms, webhooks |
| reports | accounts, audit_log, base, content_engine, form_engine, learner_management, learner_progress, organisations, site_aware_models | role_based_permissions |
| revision | accounts, base, content_engine, form_engine, learner_progress, site_aware_models | — |
| role_based_permissions | accounts, audit_log, base, organisations, site_aware_models | learner_management |
| site_aware_models | base | accounts, audit_log, content_engine, learner_management, learner_progress, organisations |
| tiktok_pixel | base | accounts, content_engine, learner_management |
| webhooks | base, site_aware_models | accounts, audit_log |
| xapi_learning_record_store | — | — |

## Legend

- `A --> B` — `A` imports from `B` at runtime, or has a model relation to `B` by string label or the user model.
- `A -.-> B` — `A` imports from `B` only in test code (tests, conftest, factories).
- Apps with no edges are self-contained.
