"""Read the extracted packages a project configures.

usage: packages.py [--project DIR] list
       packages.py [--project DIR] root
       packages.py [--project DIR] get <package> <key>
       packages.py [--project DIR] worktree <package>
       packages.py [--project DIR] links
       packages.py [--project DIR] pin <package> <ref>

The packages are the `### <distribution>` headings under `## Packages` in
`.claude/xpkg/config.md`; each holds `- <Key>: <value>` lines. The same heading in
`config.local.md` overrides it key by key.

`root` prints the project whose config is read. `worktree` prints the directory paired with the current branch: `<Repo>/<Link worktree>`,
or `<Repo>/<current branch>` without that key. `links` prints every such directory that
holds a `pyproject.toml`, one per line. `pin` rewrites the package's git ref in
`pyproject.toml`.
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path

CONFIG_DIR = Path(".claude") / "xpkg"
CONFIG_FILES = ("config.md", "config.local.md")
DEFAULT_MAIN_BRANCH = "main"

SECTION = re.compile(r"^## (?P<title>.+?)\s*$")
PACKAGE = re.compile(r"^### (?P<name>.+?)\s*$")
BULLET = re.compile(r"^- (?P<key>[^:]+):[ \t]*(?P<value>.*?)\s*$")

Packages = dict[str, dict[str, str]]


def _git_output(*args: str) -> str:
    result = subprocess.run(  # noqa: S603
        ["git", *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() if result.returncode == 0 else ""


def project_root(explicit: Path | None) -> Path:
    """The project whose config is read: `--project`, else the session's, else the git work tree."""
    if explicit is not None:
        return explicit
    from_session = os.getenv("CLAUDE_PROJECT_DIR", "")
    if from_session:
        return Path(from_session)
    top_level = _git_output("rev-parse", "--show-toplevel")
    return Path(top_level) if top_level else Path.cwd()


def parse_packages(text: str) -> Packages:
    """The non-empty keys of every package heading under `## Packages`."""
    packages: Packages = {}
    in_section = False
    current: dict[str, str] | None = None
    for line in text.splitlines():
        section = SECTION.match(line)
        if section:
            in_section = section["title"] == "Packages"
            current = None
            continue
        if not in_section:
            continue
        package = PACKAGE.match(line)
        if package:
            current = packages.setdefault(package["name"], {})
            continue
        bullet = BULLET.match(line)
        if bullet and current is not None and bullet["value"]:
            current[bullet["key"].strip()] = bullet["value"]
    return packages


def load_packages(root: Path) -> Packages:
    packages: Packages = {}
    for file_name in CONFIG_FILES:
        path = root / CONFIG_DIR / file_name
        if not path.is_file():
            continue
        for name, keys in parse_packages(path.read_text(encoding="utf-8")).items():
            packages.setdefault(name, {}).update(keys)
    return packages


def main_branch(keys: dict[str, str]) -> str:
    return keys.get("Main branch", DEFAULT_MAIN_BRANCH)


def paired_worktree(keys: dict[str, str], branch: str) -> Path | None:
    """The package directory this branch works in, whether or not it exists yet.

    A branch named like the package's main branch pairs with nothing: only an explicit
    `Link worktree` reaches the package's main worktree.
    """
    repo = keys.get("Repo", "")
    if not repo:
        return None
    explicit = keys.get("Link worktree", "")
    if explicit:
        return Path(repo) / explicit
    if not branch or branch == main_branch(keys):
        return None
    return Path(repo) / branch


def current_branch(root: Path) -> str:
    """The branch checked out in the project, wherever the script was started."""
    return _git_output("-C", str(root), "branch", "--show-current")


def pin(pyproject: Path, package: str, ref: str) -> None:
    """Point the package's `<name> @ git+<url>@<ref>` requirement at `ref`."""
    requirement = re.compile(
        rf'(?P<head>"{re.escape(package)}\s*@\s*git\+[^"]+@)[^"#@]+(?P<tail>["#])'
    )
    text = pyproject.read_text(encoding="utf-8")
    pinned, count = requirement.subn(rf"\g<head>{ref}\g<tail>", text)
    if count != 1:
        raise SystemExit(
            f"{pyproject} holds {count} git requirements for {package}; expected 1"
        )
    pyproject.write_text(pinned, encoding="utf-8")


def _package(packages: Packages, name: str) -> dict[str, str]:
    if name not in packages:
        raise SystemExit(
            f"{name} is not a package under ## Packages in {CONFIG_DIR / 'config.md'}"
        )
    return packages[name]


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--project", type=Path, default=None)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("root")
    get = commands.add_parser("get")
    get.add_argument("package")
    get.add_argument("key")
    worktree = commands.add_parser("worktree")
    worktree.add_argument("package")
    commands.add_parser("links")
    pin_command = commands.add_parser("pin")
    pin_command.add_argument("package")
    pin_command.add_argument("ref")
    return parser


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv[1:])
    root = project_root(args.project)
    packages = load_packages(root)
    if args.command == "root":
        print(root)  # noqa: T201
    elif args.command == "list":
        for name in packages:
            print(name)  # noqa: T201
    elif args.command == "get":
        keys = _package(packages, args.package)
        default = DEFAULT_MAIN_BRANCH if args.key == "Main branch" else ""
        print(keys.get(args.key, default))  # noqa: T201
    elif args.command == "worktree":
        directory = paired_worktree(
            _package(packages, args.package), current_branch(root)
        )
        if directory is None:
            return 1
        print(directory)  # noqa: T201
    elif args.command == "links":
        branch = current_branch(root)
        for keys in packages.values():
            directory = paired_worktree(keys, branch)
            if directory is not None and (directory / "pyproject.toml").is_file():
                print(directory)  # noqa: T201
    elif args.command == "pin":
        _package(packages, args.package)
        pin(root / "pyproject.toml", args.package, args.ref)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
