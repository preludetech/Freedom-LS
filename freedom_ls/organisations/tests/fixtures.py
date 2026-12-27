"""Organisation fixtures, shared with the apps that depend on `organisations`."""

import pytest

from freedom_ls.organisations.models import Organisation
from freedom_ls.tests.storages import PathlessFileSystemStorage, bind_pathless_storage


@pytest.fixture
def pathless_logo_storage(tmp_path, monkeypatch) -> PathlessFileSystemStorage:
    """Put a storage double whose `.path()` raises behind the logo fields.

    Not autouse: most tests want the ordinary storage. This one exists to
    prove that a specific code path never calls `.path()`, whatever backend
    is configured -- so it is opted into only by the tests making that claim.
    """
    return bind_pathless_storage(
        monkeypatch,
        tmp_path,
        Organisation._meta.get_field("logo"),
        Organisation._meta.get_field("logo_on_dark"),
    )
