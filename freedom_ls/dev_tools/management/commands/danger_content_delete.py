import djclick as click

from django.apps import apps
from django.db import transaction

from freedom_ls.content_engine.models import (
    Activity,
    Article,
    ContentCollectionItem,
    ContentOwnership,
    Course,
    CoursePart,
    CourseReferencePart,
    File,
    Topic,
)
from freedom_ls.dev_tools.guard import require_dev_tools_enabled
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    FormQuestionVersion,
    QuestionOption,
    delete_question_versions,
)


@click.command()
@click.option(
    "--yes",
    "-y",
    is_flag=True,
    help="Skip confirmation prompt and delete all content immediately",
)
def command(yes: bool) -> None:
    """
    Delete all content from the content engine.

    WARNING: This is a destructive operation that cannot be undone!
    """
    require_dev_tools_enabled()

    # Get counts before deletion
    # The form rows come before Topics and Course Parts: a FormQuestionTopic or
    # FormQuestionCoursePart row PROTECTs the topic or part it names, and is
    # removed only when its question is deleted.
    models_to_delete = [
        ("Forms", Form),
        ("Form Pages", FormPage),
        ("Form Content", FormContent),
        ("Form Questions", FormQuestion),
        ("Question Options", QuestionOption),
        ("Topics", Topic),
        ("Activities", Activity),
        ("Course Reference Parts", CourseReferencePart),
        ("Courses", Course),
        ("Course Parts", CoursePart),
        ("Articles", Article),
        ("Collection Items", ContentCollectionItem),
        ("Files", File),
        # Ownership has no foreign key to the row it names, so it is cleared
        # on its own: a row created again with the same uuid starts unowned.
        # Counted with the rest so a leftover ownership alone still runs.
        ("Content Ownerships", ContentOwnership),
    ]

    click.secho("\nContent to be deleted:", fg="yellow", bold=True)
    total_count = 0
    for name, model in models_to_delete:
        count = model.objects.all().count()
        total_count += count
        if count > 0:
            click.secho(f"  {name}: {count}", fg="yellow")
    version_count = FormQuestionVersion.objects.all().count()
    total_count += version_count
    if version_count > 0:
        click.secho(f"  Question Versions: {version_count}", fg="yellow")

    if total_count == 0:
        click.secho("\nNo content found to delete.", fg="green")
        return

    click.secho(f"\nTotal items to delete: {total_count}", fg="red", bold=True)

    # Confirm deletion
    if not yes:
        click.secho(
            "\nWARNING: This will permanently delete ALL content!", fg="red", bold=True
        )
        if not click.confirm("Are you sure you want to continue?"):
            click.secho("Deletion cancelled.", fg="green")
            return

    # Delete all content in a transaction
    click.secho("\nDeleting content...", fg="yellow")

    with transaction.atomic():
        deleted_counts = {}

        # Progress is PROTECTed against content deletion, so it is cleared
        # first and deliberately: deleting all content while keeping progress
        # pointing at it is not a state anyone wants. QuestionAnswer.question is
        # PROTECTed the same way, so it goes first here too -- move it later and
        # the FormQuestion delete below fails. A CourseApplication RESTRICTs the
        # form progress record it names, so the applications go before the
        # sittings. Course registrations PROTECT the course they name, so they
        # come after CourseProgress (which PROTECTs the registration that
        # granted it) and before the course delete below. Same order as
        # danger_clear_all_course_progress. Fetched through the app registry
        # rather than imported, so content_engine gains no dependency on either
        # app -- both already depend on it.
        deletion_order = [
            ("freedom_ls_form_engine", "QuestionAnswer"),
            ("freedom_ls_learner_progress", "CourseFormAttempt"),
            ("freedom_ls_form_engine", "FormProgress"),
            ("freedom_ls_learner_progress", "TopicProgress"),
            ("freedom_ls_learner_progress", "CourseProgress"),
            ("freedom_ls_learner_management", "LearnerCourseRegistration"),
            ("freedom_ls_learner_management", "CohortCourseRegistration"),
            # A course PROTECTs the comments left on it.
            ("freedom_ls_content_comments", "ContentComment"),
        ]
        # course_applications is the one optional app in the chain.
        if apps.is_installed("freedom_ls.course_applications"):
            deletion_order.insert(
                0, ("freedom_ls_course_applications", "CourseApplication")
            )
        # Rules PROTECT the course they name, so they go after the registrations
        # that explain them and before the course delete below. Appended, not
        # inserted: nothing above depends on a rule.
        if apps.is_installed("freedom_ls.registration_rules"):
            deletion_order.append(("freedom_ls_registration_rules", "RegistrationRule"))
        for app_label, label in deletion_order:
            apps.get_model(app_label, label).objects.all().delete()

        # Versions PROTECT their question and answers are gone by now. Counted
        # before the delete: the raw delete reports no row count.
        if version_count:
            delete_question_versions(FormQuestion._base_manager.all())
            deleted_counts["Question Versions"] = version_count

        # Delete in reverse dependency order to avoid FK issues
        for name, model in models_to_delete:
            count, _ = model.objects.all().delete()
            if count > 0:
                deleted_counts[name] = count

    # Report results
    click.secho("\nDeletion complete!", fg="green", bold=True)
    for name, count in deleted_counts.items():
        click.secho(f"  Deleted {count} {name}", fg="green")
