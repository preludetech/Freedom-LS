"""Make the QA login work: create or restore the user QA walks sign in as.

The user is the one `## QA Login` in `.claude/sdd/config.md` names, with the
project's dev password convention (the password equals the email). A rerun
resets the password, the active, staff and superuser flags, the verified
email and the user's site, so a walk logs in first time whatever an earlier
run did to the account. The password is never printed.

Without `--site-name` it uses the dev site (FORCE_SITE_NAME) and runs
`create_demo_data` first when a fresh database has no such site.

Run: `uv run python manage.py qa_ensure_login`
"""

from django.contrib.sites.models import Site
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError, CommandParser

from freedom_ls.accounts.models import User
from freedom_ls.dev_tools.guard import require_dev_tools_enabled
from freedom_ls.dev_tools.management.commands.create_demo_data import (
    Command as CreateDemoDataCommand,
)
from freedom_ls.site_aware_models.config import config

QA_LOGIN_EMAIL = "demodev@email.com"


class Command(BaseCommand):
    help = "Create or restore the user that QA walks log in as."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument(
            "--site-name",
            default=None,
            help=(
                "Site the user must log in on. Defaults to FORCE_SITE_NAME, "
                "created with create_demo_data when missing."
            ),
        )

    def handle(self, *args: object, **options: object) -> None:
        require_dev_tools_enabled()
        site_name = options["site_name"]
        if site_name is None:
            site_name = config.FORCE_SITE_NAME
            if not Site.objects.filter(name=site_name).exists():
                call_command(
                    "create_demo_data", "--yes", stdout=self.stdout, stderr=self.stderr
                )
        site = Site.objects.filter(name=str(site_name)).first()
        if site is None:
            raise CommandError(f"Site '{site_name}' not found.")

        user = User._base_manager.filter(email__iexact=QA_LOGIN_EMAIL).first()
        if user is None:
            user = User(email=QA_LOGIN_EMAIL)
        user.site = site
        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        user.set_password(QA_LOGIN_EMAIL)
        user.save()
        CreateDemoDataCommand._ensure_verified_email(user)
        self.stdout.write(
            self.style.SUCCESS(f"QA login {QA_LOGIN_EMAIL} is ready on {site.name}.")
        )
