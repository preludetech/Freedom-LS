"""Check that each extracted package installed here is the commit uv.lock records.

usage: check_package_pins.py [--lock FILE] [--project DIR] [--landing]
                             [--direct-url-dir DIR]

Run it with the project environment's own interpreter. A git install records its commit.
An editable install records only a directory, so its commit and cleanliness are read from
that worktree. `--landing` adds what must hold before the branch lands: the pin is a
release tag, not a commit or a branch; the paired package worktree is gone; and the locked
commit is on the package's main branch. When the package's `Repo` has an `origin`, its tags
and main branch are fetched first and the commit is checked against origin's main branch, so
a `Repo` that is behind origin does not fail. Prints every failure with the next step and
exits 1, or exits 0.

`--lock` defaults to `uv.lock` in the project. A machine without the package's `Repo`
cannot tell a tag from a branch, so there `--landing` refuses only a commit pin.

`--direct-url-dir` reads `<package>.json` from a directory instead of the installed
distributions.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import re
import subprocess
import sys
import tomllib
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from urllib.request import url2pathname

from packages import (
    current_branch,
    load_packages,
    main_branch,
    paired_worktree,
    project_root,
)

COMMIT = re.compile(r"^[0-9a-f]{7,40}$")
SYNC_STEP = "Commit in the package worktree, then run /xpkg:sync_pin."
FINISH_STEP = "Run /xpkg:finish_packages."


def locked_source(lock_path: Path, package: str) -> tuple[str, str]:
    """(requested ref, commit) uv.lock records for the package's git source."""
    locked = tomllib.loads(lock_path.read_text(encoding="utf-8"))["package"]
    source = next((p["source"] for p in locked if p["name"] == package), None)
    if source is None or "git" not in source:
        raise SystemExit(f"{lock_path} records no git source for {package}")
    url, _, commit = str(source["git"]).rpartition("#")
    query = parse_qs(urlparse(url).query)
    ref = next((query[key][0] for key in ("rev", "tag", "branch") if key in query), "")
    return ref, commit


def direct_url_text(package: str, direct_url_dir: Path | None) -> str | None:
    """The installed copy's PEP 610 record, or None when the package is not installed."""
    if direct_url_dir is not None:
        path = direct_url_dir / f"{package}.json"
        return path.read_text(encoding="utf-8") if path.is_file() else None
    try:
        text = importlib.metadata.distribution(package).read_text("direct_url.json")
    except importlib.metadata.PackageNotFoundError:
        return None
    if text is None:
        raise SystemExit(f"{package} was not installed from a git URL or a directory")
    return text


def _git(directory: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        ["git", "-C", str(directory), *args],  # noqa: S607
        capture_output=True,
        text=True,
        check=False,
    )


def _git_output(directory: Path, *args: str) -> str:
    result = _git(directory, *args)
    if result.returncode != 0:
        raise SystemExit(result.stderr.strip() or f"git {' '.join(args)} failed")
    return result.stdout.strip()


def installed_state(direct_url: dict[str, object]) -> tuple[str, bool]:
    """(commit, has uncommitted changes) of the installed copy."""
    vcs_info = direct_url.get("vcs_info")
    if isinstance(vcs_info, dict):
        commit = vcs_info.get("commit_id")
        if isinstance(commit, str):
            return commit, False
    url = direct_url.get("url")
    if not isinstance(url, str):
        raise SystemExit("direct_url.json has no url")
    directory = Path(url2pathname(urlparse(url).path))
    head = _git_output(directory, "rev-parse", "HEAD")
    return head, bool(_git_output(directory, "status", "--porcelain"))


def pin_failures(
    package: str, keys: dict[str, str], locked: str, text: str | None
) -> list[str]:
    if text is None:
        return [f"{package}: not installed"]
    commit, dirty = installed_state(json.loads(text))
    if commit == locked and not dirty:
        return []
    # A package linked by `Link worktree` has no branch to pin: only a release moves its pin.
    step = FINISH_STEP if keys.get("Link worktree") else SYNC_STEP
    return [
        f"{package}: installed {commit}{' (uncommitted changes)' if dirty else ''}, "
        f"locked {locked}. {step}"
    ]


def landing_failures(
    package: str, keys: dict[str, str], branch: str, ref: str, locked: str
) -> list[str]:
    failures: list[str] = []
    if COMMIT.match(ref):
        failures.append(
            f"{package}: pinned to commit {ref}, not a release. {FINISH_STEP}"
        )
    repo = keys.get("Repo", "")
    if not repo or not Path(repo).is_dir():
        return failures
    main = main_branch(keys)
    main_tip = main
    if _git(Path(repo), "remote", "get-url", "origin").returncode == 0:
        fetched = _git(Path(repo), "fetch", "--quiet", "--tags", "origin", main)
        if fetched.returncode != 0:
            return [
                *failures,
                f"{package}: could not fetch {main} and the tags from origin: "
                f"{fetched.stderr.strip()}",
            ]
        main_tip = "FETCH_HEAD"
    is_tag = _git(Path(repo), "show-ref", "--verify", "--quiet", f"refs/tags/{ref}")
    if not COMMIT.match(ref) and is_tag.returncode != 0:
        failures.append(
            f"{package}: pinned to {ref or 'no ref'}, which is not a release tag. "
            f"{FINISH_STEP}"
        )
    worktree = paired_worktree(keys, branch)
    if worktree is not None and not keys.get("Link worktree") and worktree.exists():
        failures.append(f"{package}: paired worktree {worktree} remains. {FINISH_STEP}")
    on_main = _git(Path(repo), "merge-base", "--is-ancestor", locked, main_tip)
    if on_main.returncode != 0:
        failures.append(
            f"{package}: locked commit {locked} is not on the package's {main} branch. "
            f"{FINISH_STEP}"
        )
    return failures


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--lock", type=Path, default=None)
    parser.add_argument("--project", type=Path, default=None)
    parser.add_argument("--landing", action="store_true")
    parser.add_argument("--direct-url-dir", type=Path, default=None)
    return parser


def main(argv: list[str]) -> int:
    args = _parser().parse_args(argv[1:])
    root = project_root(args.project)
    packages = load_packages(root)
    branch = current_branch(root)
    lock = args.lock or root / "uv.lock"
    failures: list[str] = []
    for package, keys in packages.items():
        ref, locked = locked_source(lock, package)
        failures += pin_failures(
            package, keys, locked, direct_url_text(package, args.direct_url_dir)
        )
        if args.landing:
            failures += landing_failures(package, keys, branch, ref, locked)
    for failure in failures:
        print(failure)  # noqa: T201
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
