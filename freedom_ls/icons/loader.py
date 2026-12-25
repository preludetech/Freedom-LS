import json
from pathlib import Path
from typing import TypedDict

from django.contrib.staticfiles import finders

from freedom_ls.icons.config import config


class IconEntry(TypedDict, total=False):
    body: str
    left: float
    top: float
    width: float
    height: float


class IconifyData(TypedDict, total=False):
    prefix: str
    icons: dict[str, IconEntry]
    left: int
    top: int
    width: int
    height: int


# The size build_svg draws an entry with when neither the entry nor its file gives one.
DEFAULT_ICON_SIZE = 24

_cache: dict[tuple[str, Path | None], IconifyData] = {}

# What usable_iconify_dir() resolved for each raw setting value, so rendering stats the
# directory once per value rather than once per icon.
_dir_cache: dict[str | Path | None, Path | None] = {}

# Where each custom set's `data` value was found, so rendering runs the staticfiles finders
# once per value rather than once per icon.
_custom_path_cache: dict[str | Path, Path] = {}

# Bundled data lives inside the app and uses node_modules/@iconify-json's layout, so one
# lookup reads either root.
BUNDLED_DATA_DIR = Path(__file__).resolve().parent / "data"

PACKAGE_MAP: dict[str, str] = {
    "heroicons": "heroicons",
    "lucide": "lucide",
    "tabler": "tabler",
    "phosphor": "ph",
}


class HostFileError(ValueError):
    """A host-supplied file path that is empty, unsafe or not found.

    `code` names the fault.
    """

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.code = code


def find_host_file(value: str | Path) -> Path:
    """An absolute path as given; a relative path or string through the staticfiles finders.

    Template loaders are not used because they would parse `{{`.
    """
    text = str(value).strip()
    if not text:
        raise HostFileError("the path is empty", code="empty_path")
    path = Path(text)
    if path.is_absolute():
        if not path.is_file():
            raise HostFileError(f"{text!r} does not exist", code="missing_file")
        return path
    if ".." in path.parts:
        raise HostFileError(f"{text!r} may not contain '..'", code="parent_directory")
    found = finders.find(text)
    if not found:
        raise HostFileError(
            f"{text!r} was not found by the staticfiles finders", code="not_in_finders"
        )
    found_path = Path(found)
    # The finders also return directories.
    if not found_path.is_file():
        raise HostFileError(f"{text!r} is not a file", code="not_a_file")
    return found_path


def set_file(root: Path, set_name: str) -> Path:
    """The icons.json of `set_name` under `root`, in node_modules' layout."""
    return root / PACKAGE_MAP[set_name] / "icons.json"


def usable_iconify_dir() -> Path | None:
    """The configured directory when it is an absolute path to an existing directory.

    Anything else means bundled data only, so rendering and icons.E008 agree on what counts.
    """
    value = config.SEMANTIC_ICONS_ICONIFY_DIR
    if value is None:
        return None
    if value not in _dir_cache:
        path = Path(value)
        _dir_cache[value] = (
            path.resolve() if path.is_absolute() and path.is_dir() else None
        )
    return _dir_cache[value]


def _read(path: Path) -> IconifyData:
    data: IconifyData = json.loads(path.read_text())
    return data


def load_iconify_data(set_name: str) -> IconifyData:
    """The bundled data for the set, with the configured directory's entries laid over it."""
    if set_name not in PACKAGE_MAP:
        return _load_custom_set(set_name)
    directory = usable_iconify_dir()
    # Keyed on the directory too, so a changed setting never serves data cached under another.
    key = (set_name, directory)
    if key not in _cache:
        data = _read(set_file(BUNDLED_DATA_DIR, set_name))
        if directory is not None and set_file(directory, set_name).is_file():
            data = _overlay(data, _read(set_file(directory, set_name)))
        _cache[key] = data
    return _cache[key]


def _load_custom_set(set_name: str) -> IconifyData:
    """A host's own Iconify file, read as given: the configured directory never overlays it."""
    from freedom_ls.icons import registry

    custom = registry.icon_sets().get(set_name)
    if custom is None or custom.data is None:
        raise ValueError(
            f"Unknown icon set: {set_name!r}. Available: {sorted(registry.icon_sets())}"
        )
    if custom.data not in _custom_path_cache:
        _custom_path_cache[custom.data] = find_host_file(custom.data)
    path = _custom_path_cache[custom.data]
    key = (set_name, path)
    if key not in _cache:
        data = _read(path)
        loaded: object = data
        if not isinstance(loaded, dict) or not isinstance(loaded.get("icons"), dict):
            raise ValueError(f"{str(path)!r} is not Iconify JSON")
        _cache[key] = data
    return _cache[key]


def _overlay(bundled: IconifyData, full: IconifyData) -> IconifyData:
    """Bundled entries with the full file's entries laid over them, glyph by glyph.

    The merged root size is the bundled file's. A full-file entry whose effective size
    differs from that root carries its size explicitly, so it still draws at its own size.
    """
    default = (DEFAULT_ICON_SIZE, DEFAULT_ICON_SIZE)
    root = _size(bundled, default)
    full_root = _size(full, default)
    icons = dict(bundled["icons"])
    for name, entry in full["icons"].items():
        size = _size(entry, full_root)
        merged: IconEntry = {**entry}
        if size != root:
            merged["width"], merged["height"] = size
        icons[name] = merged
    return {**bundled, "icons": icons}


def _size(
    node: IconifyData | IconEntry, fallback: tuple[float, float]
) -> tuple[float, float]:
    """A file's or entry's own (width, height), each falling back to `fallback`."""
    return (node.get("width", fallback[0]), node.get("height", fallback[1]))


def clear_cache() -> None:
    """Forget every loaded set, so the next read sees the current settings and files."""
    from freedom_ls.icons import registry, svg

    svg.clear_cache()
    _cache.clear()
    _dir_cache.clear()
    _custom_path_cache.clear()
    registry.clear_cache()
