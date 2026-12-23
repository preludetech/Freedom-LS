"""Factories for content_engine models."""

from datetime import date

import factory

from django.contrib.contenttypes.models import ContentType as DjangoContentType
from django.utils.text import slugify

from freedom_ls.content_engine.models import (
    Activity,
    Article,
    ArticleVisibility,
    ContentCollectionItem,
    ContentOwnership,
    ContentRepo,
    ContentRepoSave,
    ContentSave,
    ContentSaveSource,
    Course,
    CourseCategory,
    CoursePart,
    CoursePartChildDueDate,
    CourseReferencePart,
    File,
    Topic,
)
from freedom_ls.site_aware_models.factories import SiteAwareFactory


class TopicFactory(SiteAwareFactory):
    """Factory for Topic model."""

    class Meta:
        model = Topic

    title = factory.Sequence(lambda n: f"Topic {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    file_path = ""


class ArticleFactory(SiteAwareFactory):
    """Factory for Article model."""

    class Meta:
        model = Article

    title = factory.Sequence(lambda n: f"Article {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    file_path = ""
    published_on = factory.LazyFunction(date.today)
    visibility = ArticleVisibility.PUBLISHED


class ActivityFactory(SiteAwareFactory):
    """Factory for Activity model."""

    class Meta:
        model = Activity

    title = factory.Sequence(lambda n: f"Activity {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    category = "general"
    level = 1
    file_path = ""


class CourseCategoryFactory(SiteAwareFactory):
    """Factory for CourseCategory model."""

    class Meta:
        model = CourseCategory

    title = factory.Sequence(lambda n: f"Category {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    file_path = ""


class CourseFactory(SiteAwareFactory):
    """Factory for Course model."""

    class Meta:
        model = Course

    title = factory.Sequence(lambda n: f"Course {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    file_path = ""


class CoursePartFactory(SiteAwareFactory):
    """Factory for CoursePart model."""

    class Meta:
        model = CoursePart

    title = factory.Sequence(lambda n: f"Course Part {n}")
    slug = factory.LazyAttribute(lambda obj: slugify(obj.title))
    file_path = ""


class ContentCollectionItemFactory(SiteAwareFactory):
    """Factory for ContentCollectionItem model.

    Usage:
        course = CourseFactory()
        topic = TopicFactory()
        item = ContentCollectionItemFactory(collection_object=course, child_object=topic)
    """

    class Meta:
        model = ContentCollectionItem
        exclude = ["collection_object", "child_object"]

    collection_object = None
    child_object = None

    collection_type = factory.LazyAttribute(
        lambda obj: DjangoContentType.objects.get_for_model(obj.collection_object)
    )
    collection_id = factory.LazyAttribute(lambda obj: obj.collection_object.pk)
    child_type = factory.LazyAttribute(
        lambda obj: DjangoContentType.objects.get_for_model(obj.child_object)
    )
    child_id = factory.LazyAttribute(lambda obj: obj.child_object.pk)
    order = 0


class CoursePartChildDueDateFactory(SiteAwareFactory):
    """Factory for CoursePartChildDueDate; the caller supplies both placements."""

    class Meta:
        model = CoursePartChildDueDate

    due_days_after_registration = 3


class CourseReferencePartFactory(SiteAwareFactory):
    """Factory for CourseReferencePart; the course and part are built unless supplied."""

    class Meta:
        model = CourseReferencePart

    course = factory.SubFactory(CourseFactory)
    course_part = factory.SubFactory(CoursePartFactory)
    order = factory.Sequence(lambda n: n)


class FileFactory(SiteAwareFactory):
    """Factory for File model."""

    class Meta:
        model = File

    file_path = factory.Sequence(lambda n: f"files/test_file_{n}.txt")
    original_filename = factory.Faker("file_name")
    mime_type = "text/plain"
    file = factory.django.FileField(filename="test.txt")


class ContentSaveFactory(SiteAwareFactory):
    """Factory for ContentSave model."""

    class Meta:
        model = ContentSave

    generate_uuids = False


class ContentSaveSourceFactory(factory.django.DjangoModelFactory):
    """Factory for ContentSaveSource model."""

    class Meta:
        model = ContentSaveSource

    content_save = factory.SubFactory(ContentSaveFactory)
    order = factory.Sequence(lambda n: n)
    repo_path = ""
    commit = factory.Sequence(lambda n: f"{n:040x}")


class ContentRepoFactory(SiteAwareFactory):
    """Factory for ContentRepo model; no token unless the caller gives one."""

    class Meta:
        model = ContentRepo

    name = factory.Sequence(lambda n: f"Content repo {n}")
    clone_url = factory.Sequence(lambda n: f"https://git.example.com/org/repo-{n}.git")
    token = None


class ContentRepoSaveFactory(SiteAwareFactory):
    """Factory for ContentRepoSave model; a pending save of the repo's `main` branch."""

    class Meta:
        model = ContentRepoSave

    content_repo = factory.SubFactory(
        ContentRepoFactory, site=factory.SelfAttribute("..site")
    )
    branch = "main"


class ContentOwnershipFactory(SiteAwareFactory):
    """Factory for ContentOwnership model.

    Usage:
        ownership = ContentOwnershipFactory(content_object=topic, content_repo=repo)
    """

    class Meta:
        model = ContentOwnership
        exclude = ["content_object"]

    content_object = None

    content_repo = factory.SubFactory(
        ContentRepoFactory, site=factory.SelfAttribute("..site")
    )
    content_type = factory.LazyAttribute(
        lambda obj: DjangoContentType.objects.get_for_model(obj.content_object)
    )
    object_id = factory.LazyAttribute(lambda obj: obj.content_object.pk)
