#!/usr/bin/env python3
"""Merge one plugin's templates into a project.

    init_plugin.py <plugin-dir> [--project DIR]

Reads the plugin's `templates/` directory and adds what the project lacks:

- `settings.json`     into `.claude/settings.json`
- `config.md`         into `.claude/<name>/config.md`
- `config.local.md`   to `.claude/<name>/config.local.md`, when that file is absent
- `gitignore`         lines into `.gitignore`
- `wrapper_scripts/*` to `.claude/<name>/scripts/`, executable, each when that file is absent

`<name>` is the `name` in the plugin's `.claude-plugin/plugin.json`. `{{plugin}}` in a template
becomes the plugin's directory: relative to the project when inside it, otherwise absolute.

Nothing already in the project is changed or removed, so a second run adds nothing. Prints one
line per addition, or `nothing to add`. The only refusal is an existing `.claude/settings.json`
that is not a JSON object: it exits 1 before writing anything.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path

type Json = dict[str, Json] | list[Json] | str | int | float | bool | None

PLACEHOLDER = "{{plugin}}"
WRAPPER_DIR = "wrapper_scripts"
KEY_BULLET = re.compile(r"^- ([^:]+):")


def plugin_reference(plugin: Path, project: Path) -> str:
    if plugin.is_relative_to(project):
        return plugin.relative_to(project).as_posix()
    return plugin.as_posix()


def merge_json(
    target: dict[str, Json], template: dict[str, Json], path: str, added: list[str]
) -> None:
    """Add to `target` what `template` holds and it lacks; an existing value is kept."""
    for key, value in template.items():
        here = f"{path}.{key}" if path else key
        if key not in target:
            if isinstance(value, dict):
                target[key] = {}
            elif isinstance(value, list):
                target[key] = []
            else:
                target[key] = value
                added.append(f"settings.json: set {here}")
                continue
        existing = target[key]
        if isinstance(existing, dict) and isinstance(value, dict):
            merge_json(existing, value, here, added)
        elif isinstance(existing, list) and isinstance(value, list):
            for item in value:
                if item not in existing:
                    existing.append(item)
                    added.append(f"settings.json: added to {here}: {json.dumps(item)}")


def split_sections(text: str) -> list[list[str]]:
    """The lines before the first `## ` heading, then one list of lines per section."""
    sections: list[list[str]] = [[]]
    for line in text.splitlines():
        if line.startswith("## "):
            sections.append([])
        sections[-1].append(line)
    return sections


def without_trailing_blanks(lines: list[str]) -> list[str]:
    end = len(lines)
    while end and not lines[end - 1].strip():
        end -= 1
    return lines[:end]


def bullet_key(line: str) -> str | None:
    match = KEY_BULLET.match(line)
    return match.group(1).strip() if match else None


def merge_config(existing: str, template: str, added: list[str]) -> str:
    """Add each template section the file lacks, and each key an existing section lacks."""
    sections = [without_trailing_blanks(lines) for lines in split_sections(existing)]
    by_heading = {lines[0].strip(): lines for lines in sections[1:]}
    for wanted in split_sections(template)[1:]:
        wanted = without_trailing_blanks(wanted)
        heading = wanted[0].strip()
        current = by_heading.get(heading)
        if current is None:
            sections.append(wanted)
            added.append(f"config.md: added {heading}")
            continue
        present = {bullet_key(line) for line in current}
        for line in wanted:
            key = bullet_key(line)
            if key is not None and key not in present:
                current.append(line)
                added.append(f"config.md: added `{key}` under {heading}")
    return "\n\n".join("\n".join(lines) for lines in sections if lines) + "\n"


def merge_gitignore(existing: str, template: str, added: list[str]) -> str:
    present = {line.strip() for line in existing.splitlines()}
    missing = [
        line.strip()
        for line in template.splitlines()
        if line.strip() and line.strip() not in present
    ]
    added.extend(f".gitignore: added {line}" for line in missing)
    if existing and not existing.endswith("\n"):
        existing += "\n"
    return existing + "".join(f"{line}\n" for line in missing)


def load_object(path: Path, label: str) -> dict[str, Json]:
    try:
        loaded: Json = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise SystemExit(f"{label} is not valid JSON: {error}") from error
    if not isinstance(loaded, dict):
        raise SystemExit(f"{label} does not hold a JSON object")
    return loaded


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plugin", type=Path)
    parser.add_argument("--project", type=Path)
    arguments = parser.parse_args()

    plugin: Path = arguments.plugin.resolve()
    project: Path = (
        arguments.project or Path(os.environ.get("CLAUDE_PROJECT_DIR") or Path.cwd())
    ).resolve()
    name = load_object(plugin / ".claude-plugin" / "plugin.json", "plugin.json")["name"]
    reference = plugin_reference(plugin, project)

    def template(file_name: str) -> str | None:
        path = plugin / "templates" / file_name
        if not path.is_file():
            return None
        text = path.read_text(encoding="utf-8")
        if reference.startswith("/"):
            text = text.replace(f"./{PLACEHOLDER}", PLACEHOLDER)
        return text.replace(PLACEHOLDER, reference)

    added: list[str] = []
    writes: dict[Path, str] = {}

    settings_template = template("settings.json")
    if settings_template is not None:
        settings_path = project / ".claude" / "settings.json"
        settings = (
            load_object(settings_path, ".claude/settings.json")
            if settings_path.exists()
            else {}
        )
        before = len(added)
        wanted: Json = json.loads(settings_template)
        if isinstance(wanted, dict):
            merge_json(settings, wanted, "", added)
        if len(added) > before or not settings_path.exists():
            writes[settings_path] = (
                json.dumps(settings, indent=2, ensure_ascii=False) + "\n"
            )

    config_dir = project / ".claude" / str(name)
    config_template = template("config.md")
    if config_template is not None:
        config_path = config_dir / "config.md"
        if config_path.exists():
            before = len(added)
            merged = merge_config(
                config_path.read_text(encoding="utf-8"), config_template, added
            )
            if len(added) > before:
                writes[config_path] = merged
        else:
            writes[config_path] = config_template
            added.append(f"config.md: created .claude/{name}/config.md")

    local_template = template("config.local.md")
    local_path = config_dir / "config.local.md"
    if local_template is not None and not local_path.exists():
        writes[local_path] = local_template
        added.append(f"config.local.md: created .claude/{name}/config.local.md")

    gitignore_template = template("gitignore")
    if gitignore_template is not None:
        gitignore_path = project / ".gitignore"
        before = len(added)
        existing = (
            gitignore_path.read_text(encoding="utf-8")
            if gitignore_path.exists()
            else ""
        )
        merged = merge_gitignore(existing, gitignore_template, added)
        if len(added) > before:
            writes[gitignore_path] = merged

    scripts: list[Path] = []
    for source in sorted((plugin / "templates" / WRAPPER_DIR).glob("*")):
        script_path = config_dir / "scripts" / source.name
        script = template(f"{WRAPPER_DIR}/{source.name}")
        if script is not None and not script_path.exists():
            writes[script_path] = script
            scripts.append(script_path)
            added.append(f"scripts: created .claude/{name}/scripts/{source.name}")

    for path, text in writes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for path in scripts:
        path.chmod(0o755)

    sys.stdout.write("\n".join(added or ["nothing to add"]) + "\n")


if __name__ == "__main__":
    main()
