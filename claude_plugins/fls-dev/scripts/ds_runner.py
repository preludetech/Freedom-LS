"""Loads the generic test runner, `run_tests.py`, into the FLS scripts that read its run files."""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

CONFIG = Path(".claude") / "fls-dev" / "config.md"
DS_DIRECTORY = re.compile(r"^- ds directory:[ \t]*(\S.*?)\s*$", re.MULTILINE)


def project_root() -> Path:
    """The nearest directory holding the fls-dev config, above the current directory.

    Failing that, above this script: a script started outside the project still finds the
    project its plugin sits in.
    """
    starts = (Path.cwd(), Path(__file__).resolve().parent)
    for start in starts:
        for directory in (start, *start.parents):
            if (directory / CONFIG).is_file():
                return directory
    raise ImportError(f"no {CONFIG} above {starts[0]} or {starts[1]}")


def run_tests_path() -> Path:
    """`run_tests.py` in the ds plugin, which the project's `ds directory` key locates."""
    root = project_root()
    found = DS_DIRECTORY.search((root / CONFIG).read_text())
    if found is None:
        raise ImportError(f"set `ds directory` under ## Plugins in {root / CONFIG}")
    return root / found[1] / "scripts" / "run_tests.py"


def load_run_tests() -> ModuleType:
    """The `run_tests.py` module, imported by path.

    The runner lives in another plugin's directory, which is not a package on `sys.path`.
    """
    path = run_tests_path()
    spec = importlib.util.spec_from_file_location("ds_run_tests", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    # The runner's dataclasses look their module up in `sys.modules` while it executes.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
