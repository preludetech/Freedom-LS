import pytest

from django.db import IntegrityError, transaction

from freedom_ls.content_engine.factories import ContentRepoSaveFactory
from freedom_ls.content_engine.models import ContentRepoSave
from freedom_ls.tests.factories import SiteFactory

pytestmark = pytest.mark.django_db

IN_FLIGHT = [ContentRepoSave.Status.PENDING, ContentRepoSave.Status.RUNNING]
FINISHED = [ContentRepoSave.Status.SUCCEEDED, ContentRepoSave.Status.FAILED]


@pytest.mark.parametrize(
    ("first", "second"),
    [IN_FLIGHT, IN_FLIGHT[::-1]],
    ids=["pending-then-running", "running-then-pending"],
)
def test_a_second_in_flight_save_on_a_site_is_refused(
    mock_site_context, first: str, second: str
) -> None:
    # Arrange
    ContentRepoSaveFactory(status=first)
    # Act / Assert
    with pytest.raises(IntegrityError), transaction.atomic():
        ContentRepoSaveFactory(status=second)


@pytest.mark.parametrize("finished", FINISHED)
def test_a_finished_save_does_not_block_an_in_flight_one(
    mock_site_context, finished: str
) -> None:
    # Arrange
    ContentRepoSaveFactory(status=finished)
    # Act
    ContentRepoSaveFactory(status=ContentRepoSave.Status.PENDING)
    # Assert
    assert ContentRepoSave.objects.count() == 2


def test_another_site_may_have_an_in_flight_save(mock_site_context) -> None:
    # Arrange
    ContentRepoSaveFactory(status=ContentRepoSave.Status.RUNNING)
    # Act
    other = ContentRepoSaveFactory(
        site=SiteFactory(), status=ContentRepoSave.Status.RUNNING
    )
    # Assert
    assert other.pk is not None
