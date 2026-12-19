import pytest

from freedom_ls.qa_helpers.seed_names import email_local_part

pytestmark = pytest.mark.dev_tooling


@pytest.mark.parametrize(
    ("first", "last", "expected"),
    [
        ("Amara", "Okonkwo", "amara.okonkwo"),
        ("Sanne", "Bergström", "sanne.bergstrom"),
        ("Mary Ann", "O'Brien", "maryann.obrien"),
        ("Rustam", "Okonkwo-2", "rustam.okonkwo-2"),
    ],
)
def test_email_local_part_strips_accents_and_joins_with_a_dot(
    first: str, last: str, expected: str
) -> None:
    assert email_local_part(first, last) == expected
