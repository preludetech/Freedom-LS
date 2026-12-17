from django.db import migrations
from django.db.migrations.state import StateApps

PERMISSIONS = [
    ("view_deadlines", "Can view learners' deadlines and pause state"),
    ("change_deadlines", "Can change learners' deadlines, extensions and pauses"),
]


def create_permissions(apps: StateApps, schema_editor: object) -> None:
    """Create the two permission rows now, so the role config validates on a fresh
    database before post_migrate has run."""
    ContentType = apps.get_model("contenttypes", "ContentType")
    Permission = apps.get_model("auth", "Permission")
    content_type, _ = ContentType.objects.get_or_create(
        app_label="freedom_ls_deadlines", model="deadlineextension"
    )
    for codename, name in PERMISSIONS:
        Permission.objects.get_or_create(
            content_type=content_type, codename=codename, defaults={"name": name}
        )


class Migration(migrations.Migration):

    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("contenttypes", "0002_remove_content_type_name"),
        ("freedom_ls_deadlines", "0011_pendingeducatorrecount"),
    ]

    operations = [
        migrations.AlterModelOptions(
            name="deadlineextension",
            options={
                "permissions": [
                    ("view_deadlines", "Can view learners' deadlines and pause state"),
                    (
                        "change_deadlines",
                        "Can change learners' deadlines, extensions and pauses",
                    ),
                ]
            },
        ),
        migrations.RunPython(create_permissions, migrations.RunPython.noop),
    ]
