from django.apps.registry import Apps
from django.db import migrations
from django.db.backends.base.schema import BaseDatabaseSchemaEditor
from django.db.models.functions import Lower
from django.utils import timezone


def lower_case_addresses(
    apps: Apps, schema_editor: BaseDatabaseSchemaEditor | None
) -> None:
    """Sign-in lowercases what a person types and matches it exactly, so an
    address stored with capitals finds no account. An address another account
    holds in any letter case is left alone: which account keeps it is for a
    person to decide."""
    User = apps.get_model("freedom_ls_accounts", "User")
    EmailAddress = apps.get_model("account", "EmailAddress")

    def held_by_another(address: str, user_id: int) -> bool:
        return (
            User._base_manager.filter(email__iexact=address)
            .exclude(pk=user_id)
            .exists()
            or EmailAddress._base_manager.filter(email__iexact=address)
            .exclude(user_id=user_id)
            .exists()
        )

    for user in User._base_manager.exclude(email=Lower("email")).only("email"):
        address = user.email.lower()
        if not held_by_another(address, user.pk):
            # API clients sync on updated_at, which update() leaves alone.
            User._base_manager.filter(pk=user.pk).update(
                email=address, updated_at=timezone.now()
            )

    for row in EmailAddress._base_manager.exclude(email=Lower("email")):
        address = row.email.lower()
        if held_by_another(address, row.user_id):
            continue
        # An account may hold the address in both forms. The two become one row.
        same = EmailAddress._base_manager.filter(user_id=row.user_id, email=address)
        twin = same.first()
        if twin is None:
            EmailAddress._base_manager.filter(pk=row.pk).update(email=address)
        else:
            EmailAddress._base_manager.filter(pk=row.pk).delete()
            same.update(
                verified=twin.verified or row.verified,
                primary=twin.primary or row.primary,
            )


class Migration(migrations.Migration):

    dependencies = [
        ("account", "0009_emailaddress_unique_primary_email"),
        ("freedom_ls_accounts", "0008_alter_sitesignuppolicy_options"),
    ]

    operations = [
        migrations.RunPython(lower_case_addresses, migrations.RunPython.noop),
    ]
