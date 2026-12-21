"""Tests over the user manual's flow map, `.claude/user-docs/flows.md`."""

import re
import shlex
from dataclasses import dataclass
from pathlib import Path

import pytest
from allauth.account.models import EmailAddress
from pytest_django.fixtures import SettingsWrapper

from django.apps import apps
from django.contrib.sites.models import Site
from django.core.management import call_command
from django.db import connection
from django.db.models import Model, QuerySet
from django.test import Client

from freedom_ls.accounts.models import User
from freedom_ls.audit_log.models import AuditLogEntry
from freedom_ls.dev_tools.demo_organisations import NORTHWIND_LOGISTICS_SLUG
from freedom_ls.organisations.models import Organisation
from freedom_ls.organisations.utils import ensure_organisation

pytestmark = [pytest.mark.dev_tooling, pytest.mark.fls_internal]

FLOWS_PATH = Path(__file__).parents[4] / ".claude" / "user-docs" / "flows.md"
DEMO_COURSE_SLUG = re.compile(
    r"functionality-demo-[a-z0-9-]+"
    r"|standard-markdown-demo-finance"
    r"|content-widgets-demo-reference"
)


PERSONA_MAP_PATH = FLOWS_PATH.with_name("personas.md")
DEMO_DEV_DOMAIN = "127.0.0.1:8000"
DEMO_DEV_SUPERUSER_EMAIL = "demodev@email.com"
SEED_COMMAND_PREFIX = "uv run python manage.py "
TRAILING_COMMENT = re.compile(r"\s{2,}#.*$")
# The flows whose first persona signs up during the flow: the seed leaves the account absent.
SIGNS_UP_IN_FLOW = {"create-an-account"}
# The one flow the seeds do not cover.
SKIPPED_FLOWS = {"retire-content"}


@dataclass(frozen=True)
class Persona:
    key: str
    role: str
    email: str
    password: str
    name: str


@dataclass(frozen=True)
class FlowEntry:
    name: str
    seeds: list[str]
    start: str
    personas: list[str]

    @property
    def first_persona(self) -> str:
        return self.personas[0] if self.personas else ""


def split_outside_quotes(text: str, separator: str = ";") -> list[str]:
    """Split `text` on `separator`, ignoring any separator inside a quoted string."""
    parts: list[str] = []
    current: list[str] = []
    quote = ""
    escaped = False
    for character in text:
        if escaped:
            escaped = False
        elif character == "\\" and quote == '"':
            escaped = True
        elif quote:
            if character == quote:
                quote = ""
        elif character in "\"'":
            quote = character
        elif character == separator:
            parts.append("".join(current))
            current = []
            continue
        current.append(character)
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


def parse_flow_map(text: str) -> list[FlowEntry]:
    """Parse each `## name` entry into its seed commands, start path and first persona."""
    entries: list[FlowEntry] = []
    for block in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        name, _, body = block.partition("\n")
        seeds: list[str] = []
        start = ""
        personas: list[str] = []
        in_personas = False
        for line in body.splitlines():
            if in_personas and line.startswith("  - "):
                personas.append(
                    TRAILING_COMMENT.sub("", line.removeprefix("  - ")).strip()
                )
                continue
            in_personas = line.startswith("- Personas:")
            if line.startswith("- Seed:"):
                seed = line.removeprefix("- Seed:").strip()
                seeds = [] if seed == "none" else split_outside_quotes(seed)
            elif line.startswith("- Start:"):
                start = line.removeprefix("- Start:").strip()
        entries.append(FlowEntry(name.strip(), seeds, start, personas))
    return entries


def load_flow_map() -> list[FlowEntry]:
    return parse_flow_map(FLOWS_PATH.read_text())


def test_parse_flow_map_reads_seeds_start_and_first_persona() -> None:
    text = (
        "# Flow map\n\n"
        "## open-a-thing\n\n"
        "- Topic: Things\n"
        "- Seed: uv run python manage.py first; uv run python manage.py second --flag x\n"
        "- Start: /things/\n"
        "- Personas:\n"
        "  - rory | learner | rory@example.test | pw | Rory\n"
        "  - eve | educator | eve@example.test | pw | Eve\n"
    )

    assert parse_flow_map(text) == [
        FlowEntry(
            name="open-a-thing",
            seeds=[
                "uv run python manage.py first",
                "uv run python manage.py second --flag x",
            ],
            start="/things/",
            personas=[
                "rory | learner | rory@example.test | pw | Rory",
                "eve | educator | eve@example.test | pw | Eve",
            ],
        )
    ]


def test_parse_flow_map_keeps_a_quoted_command_whole_and_reads_none_as_no_seed() -> (
    None
):
    text = (
        "## sign-up\n\n"
        '- Seed: uv run python manage.py shell -c "import os; print(os.name)"; '
        "uv run python manage.py other\n"
        "- Start: /\n\n"
        "## admin\n\n"
        "- Seed: none\n"
        "- Start: /\n"
    )

    entries = parse_flow_map(text)

    assert [entry.seeds for entry in entries] == [
        [
            'uv run python manage.py shell -c "import os; print(os.name)"',
            "uv run python manage.py other",
        ],
        [],
    ]


def test_flow_map_has_entries() -> None:
    assert load_flow_map()


def test_no_flow_seeds_or_starts_on_a_demo_course() -> None:
    offenders = {
        entry.name: DEMO_COURSE_SLUG.findall(" ".join([*entry.seeds, entry.start]))
        for entry in load_flow_map()
        if DEMO_COURSE_SLUG.search(" ".join([*entry.seeds, entry.start]))
    }

    assert offenders == {}


def parse_persona(line: str) -> Persona:
    key, role, email, password, name = (field.strip() for field in line.split("|"))
    return Persona(key, role, email, password, name)


def persona_accounts(entry: FlowEntry) -> list[Persona]:
    """The flow's personas that are people with an account, in the entry's order."""
    personas = [parse_persona(line) for line in entry.personas]
    return [persona for persona in personas if persona.email != "none"]


def personas_without_their_account(personas: list[Persona]) -> list[Persona]:
    """The personas with no account under their email, name and password."""
    users = {
        user.email: user
        for user in User._base_manager.filter(
            email__in=[persona.email for persona in personas]
        )
    }
    return [
        persona
        for persona in personas
        if (user := users.get(persona.email)) is None
        or f"{user.first_name} {user.last_name}" != persona.name
        or not user.check_password(persona.password)
    ]


def run_seed_command(command: str) -> None:
    """Run one `Seed:` command the way the shell would, through `call_command`."""
    arguments = shlex.split(command.removeprefix(SEED_COMMAND_PREFIX))
    if arguments[0] == "shell":
        call_command("shell", command=arguments[arguments.index("-c") + 1])
    else:
        call_command(*arguments)


def run_flow_seed(entry: FlowEntry) -> None:
    """Run the flow's seed commands, then the persona map, as the manual's render does."""
    for command in entry.seeds:
        run_seed_command(command)
    call_command("qa_apply_persona_map", str(PERSONA_MAP_PATH))


def row_counts() -> dict[str, int]:
    """The row count of every model with a table, by label. A test-only stub
    model is registered once its module is imported, but its table exists only
    while the fixture that creates it runs."""
    tables = set(connection.introspection.table_names())
    return {
        model._meta.label: _countable_rows(model).count()
        for model in apps.get_models()
        if model._meta.db_table in tables
    }


def _countable_rows(model: type[Model]) -> QuerySet[Model]:
    """The rows of `model` a re-seed must not add. The audit log is append-only, so
    the entries written for a seeded course's comments outlive the comments a re-seed
    deletes and re-creates; those entries are left out."""
    rows = model._base_manager.all()
    if model is AuditLogEntry:
        return rows.exclude(action__startswith="content_comment.")
    return rows


def rows_that_changed(before: dict[str, int]) -> dict[str, tuple[int, int]]:
    """Each model whose row count is no longer its count in `before`, as (before, now)."""
    now = row_counts()
    return {
        label: (before[label], now[label])
        for label in before
        if before[label] != now[label]
    }


FLOWS = [entry for entry in load_flow_map() if entry.name not in SKIPPED_FLOWS]
flow_params = pytest.mark.parametrize(
    "entry", FLOWS, ids=[entry.name for entry in FLOWS]
)


@pytest.fixture
def demo_dev_site(db: None) -> Site:
    """What `create_demo_data` gives a developer before any seed: the DemoDev site, its
    default organisation and the `demodev@email.com` superuser, and no courses."""
    site, _ = Site.objects.get_or_create(
        domain=DEMO_DEV_DOMAIN, defaults={"name": "DemoDev"}
    )
    superuser = User(
        email=DEMO_DEV_SUPERUSER_EMAIL,
        is_staff=True,
        is_superuser=True,
        is_active=True,
        site=site,
    )
    superuser.set_password(DEMO_DEV_SUPERUSER_EMAIL)
    superuser.save()
    EmailAddress.objects.create(
        user=superuser, email=superuser.email, verified=True, primary=True
    )
    return site


@pytest.mark.django_db(transaction=True)
@flow_params
def test_a_flows_personas_exist_and_its_start_page_opens(
    entry: FlowEntry, demo_dev_site: Site, settings: SettingsWrapper
) -> None:
    settings.ALLOWED_HOSTS = [DEMO_DEV_DOMAIN.partition(":")[0]]
    run_flow_seed(entry)

    personas = persona_accounts(entry)
    first_user = User._base_manager.filter(email=personas[0].email).first()
    client = Client(HTTP_HOST=DEMO_DEV_DOMAIN)
    if entry.name in SIGNS_UP_IN_FLOW:
        assert first_user is None
    else:
        assert personas_without_their_account(personas) == []
        assert first_user is not None
        client.force_login(first_user)
    response = client.get(entry.start, follow=True)

    assert response.status_code == 200


@pytest.mark.django_db(transaction=True)
@flow_params
def test_running_a_flows_seed_twice_adds_no_rows(
    entry: FlowEntry, demo_dev_site: Site
) -> None:
    run_flow_seed(entry)
    after_first_run = row_counts()

    run_flow_seed(entry)

    assert rows_that_changed(after_first_run) == {}


@pytest.mark.django_db(transaction=True)
@flow_params
def test_a_flows_seed_gives_northwind_logistics_its_logo(
    entry: FlowEntry, demo_dev_site: Site
) -> None:
    ensure_organisation(
        demo_dev_site, "Northwind Logistics", slug_base=NORTHWIND_LOGISTICS_SLUG
    )

    run_flow_seed(entry)

    northwind = Organisation._base_manager.get(
        site=demo_dev_site, slug=NORTHWIND_LOGISTICS_SLUG
    )
    assert bool(northwind.logo)
