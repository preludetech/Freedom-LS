# ruff: noqa: T201 -- a manage.py shell script whose output is printed for the QA operator
"""Idempotent: qa.staff.noperms@email.com on DemoDev, is_staff only, no perms/grants.

Run: uv run python manage.py shell < .claude/agent-memory/sdd-qa-data-helper/qa_staff_noperms_user_script.py
"""

from allauth.account.models import EmailAddress
from guardian.models import UserObjectPermission

from django.contrib.sites.models import Site

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.models import User
from freedom_ls.learner_management.models import StaffMember
from freedom_ls.role_based_permissions.models import (
    ObjectRoleAssignment,
    SiteRoleAssignment,
    SystemRoleAssignment,
)

EMAIL = "qa.staff.noperms@email.com"
site = Site.objects.get(domain="127.0.0.1:8000")
print("site", site.pk, site.name, site.domain)

user = User.objects.filter(email=EMAIL).first()
if user is None:
    user = UserFactory(
        email=EMAIL,
        site=site,
        first_name="Stan",
        last_name="Staff",
        is_staff=True,
        is_superuser=False,
        is_active=True,
    )
    print("created user", user.pk)
else:
    print(
        "existing user",
        user.pk,
        "site",
        user.site_id,
        "staff",
        user.is_staff,
        "super",
        user.is_superuser,
        "active",
        user.is_active,
        "name",
        user.first_name,
        user.last_name,
    )
    user.site = site
    user.first_name, user.last_name = "Stan", "Staff"
    user.is_staff, user.is_superuser, user.is_active = True, False, True
    user.set_password(EMAIL)
    user.save()

print("groups removed:", list(user.groups.values_list("name", flat=True)))
user.groups.clear()
print(
    "user perms removed:",
    list(user.user_permissions.values_list("codename", flat=True)),
)
user.user_permissions.clear()
for model in (
    SystemRoleAssignment,
    SiteRoleAssignment,
    ObjectRoleAssignment,
    StaffMember,
):
    qs = model.objects.filter(user=user)
    for row in qs:
        print("removing", model.__name__, row.pk, str(row))
    print(model.__name__, "delete:", qs.delete())
qs = UserObjectPermission.objects.filter(user=user)
print("UserObjectPermission delete:", qs.delete())

others = EmailAddress.objects.filter(user=user).exclude(email=EMAIL)
print("other EmailAddress delete:", others.delete())
ea, created = EmailAddress.objects.update_or_create(
    user=user, email=EMAIL, defaults={"verified": True, "primary": True}
)
print("EmailAddress", ea.pk, "created" if created else "updated")

user.refresh_from_db()
print(
    "FINAL",
    user.pk,
    user.email,
    user.site.name,
    user.first_name,
    user.last_name,
    "active",
    user.is_active,
    "staff",
    user.is_staff,
    "super",
    user.is_superuser,
    "pw_ok",
    user.check_password(EMAIL),
    "groups",
    user.groups.count(),
    "perms",
    user.user_permissions.count(),
    "sys",
    SystemRoleAssignment.objects.filter(user=user).count(),
    "siterole",
    SiteRoleAssignment.objects.filter(user=user).count(),
    "objrole",
    ObjectRoleAssignment.objects.filter(user=user).count(),
    "staffmember",
    StaffMember.objects.filter(user=user).count(),
    "guardian",
    UserObjectPermission.objects.filter(user=user).count(),
    "emails",
    list(
        EmailAddress.objects.filter(user=user).values_list(
            "email", "verified", "primary"
        )
    ),
)
