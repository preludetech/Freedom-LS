"""Every block a template fills is defined somewhere up its `{% extends %}` chain.

Django drops a fill of an undefined block without a word, so a block renamed
in a parent template leaves its fillers rendering nothing.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from django.conf import settings
from django.template import TemplateDoesNotExist
from django.template.loader import get_template

from freedom_ls.base.theming import FREEDOM_LS_PACKAGE_DIR

pytestmark = pytest.mark.fls_internal

COMMENT_RE = re.compile(r"\{% comment[^%]*%\}.*?\{% endcomment %\}", re.DOTALL)
EXTENDS_RE = re.compile(r"\{%\s*extends\s+(.+?)\s*%\}")
BLOCK_TAG_RE = re.compile(r"\{%\s*(block|endblock)\b\s*([\w-]*)[^%]*%\}")
QUOTED_RE = re.compile(r"""^["']([^"']+)["']$""")
DEFAULT_FILTER_RE = re.compile(r"""\|\s*default:\s*["']([^"']+)["']\s*$""")

# Templates whose parent cannot be read from source, so their fills are not checked.
UNCHECKABLE_TEMPLATES: frozenset[str] = frozenset()


def _source(path: Path) -> str:
    return COMMENT_RE.sub("", path.read_text())


def _parent_name(source: str) -> str | None:
    """The parent a template names, or `None` when it has none or names one dynamically.

    A parent read from `panel_framework_shell_parent` resolves to the
    `PANEL_FRAMEWORK_SHELL_PARENT` setting, which the context processor supplies
    to every page. Any other filter expression ending in `|default:"x"`
    resolves to `x`, the parent used when the context value is absent."""
    match = EXTENDS_RE.search(source)
    if match is None:
        return None
    expression = match.group(1)
    quoted = QUOTED_RE.match(expression)
    if quoted:
        return quoted.group(1)
    if expression.startswith("panel_framework_shell_parent"):
        configured = getattr(settings, "PANEL_FRAMEWORK_SHELL_PARENT", None)
        if configured:
            return str(configured)
    default = DEFAULT_FILTER_RE.search(expression)
    return default.group(1) if default else None


def _block_names(source: str) -> tuple[set[str], set[str]]:
    """The names of the top-level blocks and of the blocks nested in another block."""
    top_level: set[str] = set()
    nested: set[str] = set()
    depth = 0
    for match in BLOCK_TAG_RE.finditer(source):
        if match.group(1) == "endblock":
            depth -= 1
            continue
        (nested if depth else top_level).add(match.group(2))
        depth += 1
    return top_level, nested


def _template_paths() -> list[Path]:
    return sorted(
        path
        for path in FREEDOM_LS_PACKAGE_DIR.glob("*/templates/**/*.html")
        if "extends" in path.read_text()
    )


def _ancestor_blocks(source: str) -> set[str] | None:
    """Every block name defined by any ancestor, or `None` when the chain cannot be read."""
    names: set[str] = set()
    parent = _parent_name(source)
    if parent is None:
        return None if EXTENDS_RE.search(source) else names
    seen: set[str] = set()
    while parent is not None and parent not in seen:
        seen.add(parent)
        try:
            parent_path = Path(get_template(parent).origin.name)
        except TemplateDoesNotExist:
            return None
        parent_source = _source(parent_path)
        top_level, nested = _block_names(parent_source)
        names |= top_level | nested
        if not EXTENDS_RE.search(parent_source):
            return names
        parent = _parent_name(parent_source)
    return None


@pytest.mark.parametrize(
    "path",
    _template_paths(),
    ids=lambda path: str(path.relative_to(FREEDOM_LS_PACKAGE_DIR)),
)
def test_every_block_a_template_fills_is_defined_by_an_ancestor(path: Path) -> None:
    source = _source(path)
    if not EXTENDS_RE.search(source):
        pytest.skip("the template extends nothing")
    relative = str(path.relative_to(FREEDOM_LS_PACKAGE_DIR))
    ancestors = _ancestor_blocks(source)
    if ancestors is None:
        assert relative in UNCHECKABLE_TEMPLATES, (
            f"{relative} extends a parent that cannot be read from source: "
            "list it in UNCHECKABLE_TEMPLATES"
        )
        return
    top_level, _ = _block_names(source)

    assert top_level <= ancestors, (
        f"{relative} fills blocks no ancestor defines: {sorted(top_level - ancestors)}"
    )


SHELL_TEMPLATE = "panel_framework/shell/base.html"
BLOCKS_THE_SHELL_REPLACES = ("body", "pre-content", "extra_body")


def _reaches_shell(source: str) -> bool:
    """Whether the `{% extends %}` chain of `source` reaches the package shell."""
    parent = _parent_name(source)
    seen: set[str] = set()
    while parent is not None and parent not in seen:
        if parent == SHELL_TEMPLATE:
            return True
        seen.add(parent)
        try:
            parent_path = Path(get_template(parent).origin.name)
        except TemplateDoesNotExist:
            return False
        parent = _parent_name(_source(parent_path))
    return False


@pytest.mark.parametrize(
    "path",
    _template_paths(),
    ids=lambda path: str(path.relative_to(FREEDOM_LS_PACKAGE_DIR)),
)
def test_no_template_extending_the_shell_fills_a_block_the_shell_replaces(
    path: Path,
) -> None:
    source = _source(path)
    if not _reaches_shell(source):
        pytest.skip("the template does not extend the panel framework shell")
    top_level, _ = _block_names(source)

    assert not top_level & set(BLOCKS_THE_SHELL_REPLACES), (
        f"{path.relative_to(FREEDOM_LS_PACKAGE_DIR)} fills blocks the shell "
        f"replaces: {sorted(top_level & set(BLOCKS_THE_SHELL_REPLACES))}"
    )
