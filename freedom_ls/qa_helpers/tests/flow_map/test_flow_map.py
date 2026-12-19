"""Tests over the user manual's flow map, `.claude/user-docs/flows.md`."""

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

pytestmark = [pytest.mark.dev_tooling, pytest.mark.fls_internal]

FLOWS_PATH = Path(__file__).parents[4] / ".claude" / "user-docs" / "flows.md"
DEMO_COURSE_SLUG = re.compile(
    r"functionality-demo-[a-z0-9-]+"
    r"|standard-markdown-demo-finance"
    r"|content-widgets-demo-reference"
)


@dataclass(frozen=True)
class FlowEntry:
    name: str
    seeds: list[str]
    start: str
    first_persona: str


def parse_flow_map(text: str) -> list[FlowEntry]:
    """Parse each `## name` entry into its seed commands, start path and first persona."""
    entries: list[FlowEntry] = []
    for block in re.split(r"^## ", text, flags=re.MULTILINE)[1:]:
        name, _, body = block.partition("\n")
        seeds: list[str] = []
        start = ""
        first_persona = ""
        lines = body.splitlines()
        for index, line in enumerate(lines):
            if line.startswith("- Seed:"):
                seeds = [
                    command.strip()
                    for command in line.removeprefix("- Seed:").split(";")
                    if command.strip()
                ]
            elif line.startswith("- Start:"):
                start = line.removeprefix("- Start:").strip()
            elif line.startswith("- Personas:") and index + 1 < len(lines):
                first_persona = lines[index + 1].strip().removeprefix("- ").strip()
        entries.append(FlowEntry(name.strip(), seeds, start, first_persona))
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
            first_persona="rory | learner | rory@example.test | pw | Rory",
        )
    ]


def test_flow_map_has_entries() -> None:
    assert load_flow_map()


@pytest.mark.xfail(strict=True, reason="some flows still start on demo courses")
def test_no_flow_seeds_or_starts_on_a_demo_course() -> None:
    offenders = {
        entry.name: DEMO_COURSE_SLUG.findall(" ".join([*entry.seeds, entry.start]))
        for entry in load_flow_map()
        if DEMO_COURSE_SLUG.search(" ".join([*entry.seeds, entry.start]))
    }

    assert offenders == {}
