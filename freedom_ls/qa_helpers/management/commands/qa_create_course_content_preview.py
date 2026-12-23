"""Seed the educator course content preview scenario.

Delete-and-recreate by slug, so it can be re-run: every course below, its
parts, topics, forms, uploaded files, registrations and progress rows are
removed first, then rebuilt. Users, organisations and cohorts are reused.

Builds on the site (default FORCE_SITE_NAME, else DemoDev), in the Your Brand
organisation, with Northwind Logistics as the second organisation:

- "Professional Communication" (published, priced, category, difficulty,
  duration, time limit, two learning outcomes, About markdown) with the outline
  Welcome / Reading / Part "Giving feedback" (Preparing what to say, Module quiz) /
  Part "Further reading" / Feedback survey. Welcome holds a picture (a real
  uploaded PNG), a file download, a flashcard, a 10-column table and a code
  block with a 200-character line. Reading holds a content-link to Welcome.
  Professional Communication belongs to Your Brand and is shared with Northwind
  Logistics. It also holds a retired topic "Writing a formal letter" placed last, and a
  reference part "Style guide" holding one topic, "Style rules".
- Content comments on Professional Communication, written through the comment
  services by Megan Fourie (profile picture) and Sipho Khumalo (initials):
  on the course, one with no selection and two replies and one on a learning
  outcome; on Welcome, two on phrases close together; on Reading, one on the
  second use of a repeated phrase and one whose text the command then edits
  away; one each on Feedback survey, its page "Your feedback", Module quiz and
  the retired "Writing a formal letter"; and one on Welcome by Northwind's educator, written
  after that educator exists. Reading, Welcome and Module quiz each hold a resolved comment too,
  Welcome one reopened after being resolved, and the course one each aged 8, 40 and 120 days.
  Each comment is dated a different number of days back, so the list reads as one in use.
  The content maintainer and the site admin below did the resolving and reopening.
- Content maintainer nomvula.dube@yourbrand.test and site admin pieter.botha@yourbrand.test,
  both with testpass123, holding those site roles.
- "Customer Service Essentials" (published, no items).
- "Professional Communication Redesign" (the preview course's shape, own copies of
  every child, ``table_of_contents_in_development=True``, published).
- "Warehouse Safety Basics" (published, one topic), an organisation course of
  Northwind Logistics only, registered to a cohort there and nowhere in Your Brand.
- Cohort "Foundations Cohort" in Your Brand, registered for the first three.
- Learner thando.mabaso@yourbrand.test / testpass123 in that cohort.
- Educator anika.jansen@yourbrand.test / testpass123, organisation_admin
  of Northwind Logistics only (via qa_create_single_org_educator).
- Educator megan.fourie@yourbrand.test / testpass123, organisation_admin of Your
  Brand only: a named educator to comment as.
- Learner lindiwe.dlamini@yourbrand.test / testpass123 in "Northwind Drivers Cohort".

Usage:
    uv run python manage.py qa_create_course_content_preview [--site-name DemoDev]
"""

from __future__ import annotations

import io
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal
from typing import cast

import djclick as click
from allauth.account.models import EmailAddress
from PIL import Image, ImageDraw

from django.contrib.sites.models import Site
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.db import transaction
from django.utils import timezone

from freedom_ls.accounts.factories import UserFactory
from freedom_ls.accounts.images import PROFILE_PICTURE_SIDE, encode_profile_picture
from freedom_ls.accounts.models import User
from freedom_ls.content_comments.models import Anchor, ContentComment
from freedom_ls.content_comments.services import (
    add_comment,
    add_reply,
    reopen_comment,
    resolve_comment,
)
from freedom_ls.content_engine.factories import (
    ContentCollectionItemFactory,
    CourseCategoryFactory,
    CourseFactory,
    CoursePartFactory,
    CourseReferencePartFactory,
    FileFactory,
    TopicFactory,
)
from freedom_ls.content_engine.models import (
    ContentCollectionItem,
    Course,
    CourseAudience,
    CourseCategory,
    CoursePart,
    CourseVisibility,
    DifficultyLevel,
    File,
    PriceKind,
    Topic,
)
from freedom_ls.dev_tools.demo_organisations import ensure_northwind_logistics
from freedom_ls.form_engine.factories import (
    FormFactory,
    FormPageFactory,
    FormQuestionFactory,
    QuestionOptionFactory,
)
from freedom_ls.form_engine.models import (
    Form,
    FormPage,
    FormProgress,
    FormQuestion,
    FormStrategy,
    QuestionOption,
    QuestionType,
    delete_question_versions,
)
from freedom_ls.learner_management.factories import (
    CohortCourseRegistrationFactory,
    CohortFactory,
    CohortMembershipFactory,
    LearnerFactory,
)
from freedom_ls.learner_management.models import (
    Cohort,
    CohortCourseRegistration,
    CohortMembership,
    Learner,
    LearnerCourseRegistration,
)
from freedom_ls.learner_progress.models import CourseProgress, TopicProgress
from freedom_ls.organisations.models import Organisation
from freedom_ls.qa_helpers.management.commands.qa_create_organisation_scenarios import (
    _pin_current_site,
    _site_context,
)
from freedom_ls.qa_helpers.management.commands.qa_create_single_org_educator import (
    _ensure_consents,
)
from freedom_ls.qa_helpers.seed_defaults import seed_site_name_option
from freedom_ls.qa_helpers.seeded_courses import ensure_picture_file
from freedom_ls.qa_helpers.your_brand import ensure_your_brand_organisation
from freedom_ls.role_based_permissions.utils import assign_site_role

PASSWORD = "testpass123"  # noqa: S105  # pragma: allowlist secret  # dev-only QA credential
DEMODEV_COHORT = "Foundations Cohort"
OTHER_ORG_COHORT = "Northwind Drivers Cohort"
LEARNER_EMAIL = "thando.mabaso@yourbrand.test"
OTHER_EDUCATOR_EMAIL = "anika.jansen@yourbrand.test"
OTHER_LEARNER_EMAIL = "lindiwe.dlamini@yourbrand.test"
CATEGORY_SLUG = "workplace-skills"

PREVIEW_SLUG = "professional-communication"
EMPTY_SLUG = "customer-service-essentials"
DRAFT_SLUG = "professional-communication-redesign"
OTHER_SLUG = "warehouse-safety-basics"
ALL_SLUGS = (PREVIEW_SLUG, EMPTY_SLUG, DRAFT_SLUG, OTHER_SLUG)

PICTURE_NAME = "communication-picture.png"
HANDOUT_NAME = "communication-handout.pdf"
PICTURE_AUTHOR_EMAIL = "megan.fourie@yourbrand.test"
INITIALS_AUTHOR_EMAIL = "sipho.khumalo@yourbrand.test"
MAINTAINER_EMAIL = "nomvula.dube@yourbrand.test"
SITE_ADMIN_EMAIL = "pieter.botha@yourbrand.test"
#: Comments on the course itself, by how many days ago each was written.
AGED_COMMENTS = {
    8: "Say in the description that learners need a headset.",
    40: "Ninety minutes looks short. My last group needed over two hours.",
    120: "The description still names the old customer service team.",
}

CODE_LINE = (
    "2026-11-10T09:15:42Z INFO request_id=7f3a9c21 path=/educator/organisations/"
    "demodev/courses/preview status=200 duration_ms=184 user=demodev@email.com "
    "note=this-line-is-deliberately-long-so-it-must-scroll"
)
CODE_LINE = (CODE_LINE + "-" * 200)[:200]


@dataclass
class Built:
    """Pks of what one outline build created, keyed by child title."""

    items: dict[str, ContentCollectionItem] = field(default_factory=dict)


# --------------------------------------------------------------------------
# Teardown
# --------------------------------------------------------------------------


def _purge(site: Site) -> None:
    """Delete every course this command owns and everything hanging off it."""
    for slug in ALL_SLUGS:
        course = Course._base_manager.filter(site=site, slug=slug).first()
        if course is None:
            continue
        click.echo(f"Removing course {course.pk} '{course}' ({slug})")
        for model in (
            CourseProgress,
            LearnerCourseRegistration,
            CohortCourseRegistration,
        ):
            result = model._base_manager.filter(course=course).delete()
            if result[0]:
                click.echo(f"  {model.__name__}: {result}")
        comments = ContentComment._base_manager.filter(course=course).delete()
        if comments[0]:
            click.echo(f"  ContentComment: {comments}")
        click.echo(f"  Course: {course.delete()}")

    prefixes = [f"{slug}-" for slug in ALL_SLUGS]
    for prefix in prefixes:
        for part in CoursePart._base_manager.filter(site=site, slug__startswith=prefix):
            items = ContentCollectionItem._base_manager.filter(
                collection_id=part.pk
            ).delete()
            click.echo(f"  Part {part.pk} '{part}': items {items}, {part.delete()}")
        for topic in Topic._base_manager.filter(site=site, slug__startswith=prefix):
            progress = TopicProgress._base_manager.filter(topic=topic).delete()
            click.echo(
                f"  Topic {topic.pk} '{topic}': progress {progress}, {topic.delete()}"
            )
        for form in Form._base_manager.filter(site=site, slug__startswith=prefix):
            progress = FormProgress._base_manager.filter(form=form).delete()
            FormPage._base_manager.filter(form=form).update(condition_option=None)
            delete_question_versions(
                FormQuestion._base_manager.filter(form_page__form=form)
            )
            click.echo(
                f"  Form {form.pk} '{form}': progress {progress}, {form.delete()}"
            )
    for f in File._base_manager.filter(
        site=site, file_path__startswith="communication-files/"
    ):
        f.file.delete(save=False)
        click.echo(f"  File {f.pk} '{f}': {f.delete()}")


# --------------------------------------------------------------------------
# Users, organisations, cohorts
# --------------------------------------------------------------------------


def _ensure_user(site: Site, email: str, first: str, last: str) -> User:
    user: User | None = User.objects.filter(email=email).first()
    if user is None:
        user = cast(
            User,
            UserFactory(
                email=email,
                first_name=first,
                last_name=last,
                password=PASSWORD,
                site=site,
            ),
        )
    else:
        user.is_active = True
        user.set_password(PASSWORD)
        user.save(update_fields=["is_active", "password"])
    EmailAddress.objects.update_or_create(
        user=user, email=email, defaults={"verified": True, "primary": True}
    )
    _ensure_consents(site, user)
    return user


def _ensure_cohort(site: Site, org: Organisation, name: str) -> Cohort:
    cohort = Cohort._base_manager.filter(site=site, organisation=org, name=name).first()
    if cohort is None:
        cohort = cast(Cohort, CohortFactory(organisation=org, name=name, site=site))
    elif not cohort.is_active:
        cohort.is_active = True
        cohort.save(update_fields=["is_active"])
    return cohort


def _ensure_member(site: Site, cohort: Cohort, user: User) -> None:
    learner = cast(
        Learner, LearnerFactory(user=user, organisation=cohort.organisation, site=site)
    )
    if not CohortMembership._base_manager.filter(
        cohort=cohort, learner=learner
    ).exists():
        CohortMembershipFactory(cohort=cohort, learner=learner, site=site)


# --------------------------------------------------------------------------
# Content
# --------------------------------------------------------------------------


def _png_bytes() -> bytes:
    image = Image.new("RGB", (1200, 700), (30, 64, 120))
    draw = ImageDraw.Draw(image)
    draw.rectangle((80, 80, 1120, 620), outline=(250, 200, 60), width=12)
    draw.ellipse((420, 170, 780, 530), fill=(250, 200, 60))
    draw.text((100, 100), "Professional Communication", fill=(255, 255, 255))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def _pdf_bytes() -> bytes:
    return (
        b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
        b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
        b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 144]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
        b"4 0 obj<</Length 52>>stream\nBT /F1 18 Tf 20 70 Td (Professional Communication handout) Tj ET\n"
        b"endstream endobj\n5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
        b"trailer<</Root 1 0 R>>\n%%EOF\n"
    )


def _ensure_files(site: Site) -> None:
    ensure_picture_file(site, f"communication-files/{PICTURE_NAME}", _png_bytes())
    FileFactory(
        file_path=f"communication-files/{HANDOUT_NAME}",
        original_filename=HANDOUT_NAME,
        mime_type="application/pdf",
        file_type=File.FileType.DOCUMENT,
        file__data=_pdf_bytes(),
        file__filename=HANDOUT_NAME,
        site=site,
    )


def _welcome_markdown() -> str:
    headers = [f"Column {n}" for n in range(1, 11)]
    rows = [
        [f"Row {r} value {c} with some extra words" for c in range(1, 11)]
        for r in range(1, 4)
    ]
    table = "\n".join(
        [
            "| " + " | ".join(headers) + " |",
            "|" + "---|" * len(headers),
            *("| " + " | ".join(row) + " |" for row in rows),
        ]
    )
    return f"""Welcome to the Professional Communication course. This topic shows the widgets you will meet in the lessons.

<c-picture src="../communication-files/{PICTURE_NAME}" alt="A gold circle inside a gold frame on a dark blue background" title="The course picture" description="Click the picture to open it in the lightbox."></c-picture>

<c-file-download src="../communication-files/{HANDOUT_NAME}" text="Download the course handout"></c-file-download>

<c-flashcard>
<c-slot name="front">

**Why put the main point first?**

</c-slot>
<c-slot name="back">

The reader may stop after the first sentence.

</c-slot>
</c-flashcard>

<c-table caption="A ten-column table that must scroll horizontally">

{table}

</c-table>

<c-code-block title="long-line.log" language="text">short line before
{CODE_LINE}
short line after</c-code-block>
"""


def _topic(site: Site, prefix: str, key: str, title: str, content: str) -> Topic:
    return cast(
        Topic,
        TopicFactory(
            title=title,
            slug=f"{prefix}-{key}",
            file_path=f"{prefix}/{key}.md",
            content=content,
            site=site,
        ),
    )


def _place(
    site: Site, collection: Course | CoursePart, child: object, order: int
) -> ContentCollectionItem:
    return cast(
        ContentCollectionItem,
        ContentCollectionItemFactory(
            collection_object=collection, child_object=child, order=order, site=site
        ),
    )


def _options(
    site: Site, question: FormQuestion, options: list[tuple[str, bool | None]]
) -> list[QuestionOption]:
    return [
        cast(
            QuestionOption,
            QuestionOptionFactory(
                question=question,
                text=text,
                value=text.lower().replace(" ", "_"),
                order=i,
                correct=correct,
                site=site,
            ),
        )
        for i, (text, correct) in enumerate(options)
    ]


def _question(
    site: Site, page: FormPage, text: str, qtype: str, order: int
) -> FormQuestion:
    return cast(
        FormQuestion,
        FormQuestionFactory(
            form_page=page,
            question=text,
            type=qtype,
            order=order,
            required=True,
            site=site,
        ),
    )


def _quiz(site: Site, prefix: str) -> Form:
    form = cast(
        Form,
        FormFactory(
            title="Module quiz",
            slug=f"{prefix}-module-quiz",
            file_path=f"{prefix}/module_one/quiz.md",
            strategy=FormStrategy.QUIZ,
            quiz_pass_percentage=50,
            quiz_show_incorrect=True,
            content="Answer the four questions below.",
            site=site,
        ),
    )
    page = cast(
        FormPage,
        FormPageFactory(
            form=form,
            title="Quiz questions",
            slug=f"{prefix}-module-quiz-p1",
            order=0,
            site=site,
        ),
    )
    mc = _question(
        site,
        page,
        "Where is the best place to give a colleague critical feedback?",
        QuestionType.MULTIPLE_CHOICE,
        0,
    )
    _options(
        site,
        mc,
        [
            ("In a team meeting", False),
            ("In a private conversation", True),
            ("In a group email", False),
        ],
    )
    cb = _question(
        site,
        page,
        "Which of these make feedback easier to act on?",
        QuestionType.CHECKBOXES,
        1,
    )
    _options(
        site,
        cb,
        [
            ("A specific example", True),
            ("A general impression", False),
            ("A clear next step", True),
            ("A comparison with a colleague", False),
        ],
    )
    dd = _question(
        site,
        page,
        "When is feedback most useful?",
        QuestionType.DROPDOWN,
        2,
    )
    _options(
        site,
        dd,
        [
            ("At the yearly review", False),
            ("Soon after the event", True),
            ("After several reminders", False),
        ],
    )
    _question(
        site,
        page,
        "How could you open a feedback conversation?",
        QuestionType.SHORT_TEXT,
        3,
    )
    return form


def _survey(site: Site, prefix: str) -> Form:
    form = cast(
        Form,
        FormFactory(
            title="Feedback survey",
            slug=f"{prefix}-feedback-survey",
            file_path=f"{prefix}/survey.md",
            strategy=FormStrategy.UNSCORED,
            quiz_show_incorrect=None,
            quiz_pass_percentage=None,
            content="Tell us how the course went.",
            site=site,
        ),
    )
    page1 = cast(
        FormPage,
        FormPageFactory(
            form=form,
            title="Your feedback",
            slug=f"{prefix}-feedback-survey-p1",
            order=0,
            site=site,
        ),
    )
    enjoy = _question(site, page1, "Did you enjoy it?", QuestionType.MULTIPLE_CHOICE, 0)
    enjoy.slug = "enjoyed"
    enjoy.save(update_fields=["slug"])
    _yes, no = _options(site, enjoy, [("Yes", None), ("No", None)])
    _question(
        site,
        page1,
        "How many hours did you spend on the course?",
        QuestionType.NUMBER,
        1,
    )
    _question(site, page1, "When did you finish?", QuestionType.DATE, 2)
    _question(site, page1, "What would you change?", QuestionType.LONG_TEXT, 3)
    upload = _question(site, page1, "Upload your notes", QuestionType.FILE_UPLOAD, 4)
    upload.required = False
    upload.save(update_fields=["required"])
    page2 = cast(
        FormPage,
        FormPageFactory(
            form=form,
            title="Tell us more",
            slug=f"{prefix}-feedback-survey-p2",
            order=1,
            site=site,
        ),
    )
    page2.condition_option = no
    page2.save(update_fields=["condition_option"])
    _question(site, page2, "What did you not enjoy?", QuestionType.LONG_TEXT, 0)
    # A third, unconditional page, so the outline shows a multi-page form
    # with a page after the conditional one.
    page3 = cast(
        FormPage,
        FormPageFactory(
            form=form,
            title="Anything else",
            slug=f"{prefix}-feedback-survey-p3",
            order=2,
            site=site,
        ),
    )
    _question(
        site, page3, "Anything else you want to tell us?", QuestionType.LONG_TEXT, 0
    )
    return form


def _build_outline(site: Site, course: Course) -> Built:
    prefix = course.slug
    built = Built()
    welcome = _topic(site, prefix, "01_welcome", "Welcome", _welcome_markdown())
    reading = _topic(
        site,
        prefix,
        "02_reading",
        "Reading",
        "Some reading for the course.\n\n"
        "Put the main point first. A busy reader may stop after one sentence.\n\n"
        "In a message to a customer, say the main point first and add the detail after it.\n\n"
        "Then say what you need and by when. 'Please send the signed form by Friday' is "
        "easier to act on than 'Please get back to me'.\n\n"
        'Go back to <c-content-link path="01_welcome.md">the Welcome topic</c-content-link> for the course handout.\n',
    )
    built.items["Welcome"] = _place(site, course, welcome, 0)
    built.items["Reading"] = _place(site, course, reading, 1)

    module_one = cast(
        CoursePart,
        CoursePartFactory(
            title="Giving feedback",
            slug=f"{prefix}-module-one",
            file_path=f"{prefix}/module_one",
            site=site,
        ),
    )
    built.items["Giving feedback"] = _place(site, course, module_one, 2)
    inside = cast(
        Topic,
        TopicFactory(
            title="Preparing what to say",
            slug=f"{prefix}-inside-the-part",
            file_path=f"{prefix}/module_one/01_inside.md",
            content="Write down what you saw, what it led to and what you would like to happen **next**.",
            site=site,
        ),
    )
    built.items["Preparing what to say"] = _place(site, module_one, inside, 0)
    built.items["Module quiz"] = _place(site, module_one, _quiz(site, prefix), 1)

    empty = cast(
        CoursePart,
        CoursePartFactory(
            title="Further reading",
            slug=f"{prefix}-empty-module",
            file_path=f"{prefix}/empty_module",
            site=site,
        ),
    )
    built.items["Further reading"] = _place(site, course, empty, 3)
    built.items["Feedback survey"] = _place(site, course, _survey(site, prefix), 4)
    return built


def _add_review_content(site: Site, course: Course, built: Built) -> Topic:
    """Add a retired topic placed last and a reference part holding one topic.
    Returns the retired topic."""
    prefix = course.slug
    old = _topic(
        site,
        prefix,
        "06_old_reading",
        "Writing a formal letter",
        "Open a formal letter with the full postal address.",
    )
    old.retired_at = timezone.now()
    old.save(update_fields=["retired_at"])
    built.items["Writing a formal letter"] = _place(site, course, old, 5)

    style_guide = cast(
        CoursePart,
        CoursePartFactory(
            title="Style guide",
            slug=f"{prefix}-style-guide",
            file_path=f"{prefix}/style_guide",
            site=site,
        ),
    )
    rules = _topic(site, prefix, "style_rules", "Style rules", "Prefer short words.")
    _place(site, style_guide, rules, 0)
    CourseReferencePartFactory(
        course=course, course_part=style_guide, order=0, site=site
    )
    return old


def _comment(
    course: Course,
    anchor: Anchor | None,
    text: str,
    author: User,
    organisation: Organisation,
    *,
    selected: tuple[str, str, str] = ("", "", ""),
    tags: Sequence[str] = (),
    days_ago: int,
) -> ContentComment:
    """`selected` is the text before the quote, the quote and the text after it."""
    prefix, quote, suffix = selected
    comment = add_comment(
        course=course,
        anchor=anchor,
        text=text,
        author=author,
        organisation=organisation,
        tags=tags,
        quote=quote,
        quote_prefix=prefix,
        quote_suffix=suffix,
    )
    ContentComment._base_manager.filter(pk=comment.pk).update(
        created_at=timezone.now() - timedelta(days=days_ago)
    )
    return comment


def _give_picture(user: User) -> None:
    if user.profile_picture:
        return
    side = PROFILE_PICTURE_SIDE
    image = Image.new("RGB", (side, side), (214, 232, 226))
    draw = ImageDraw.Draw(image)
    draw.ellipse(
        (side * 0.15, side * 0.62, side * 0.85, side * 1.3), fill=(38, 106, 98)
    )
    draw.ellipse(
        (side * 0.31, side * 0.18, side * 0.69, side * 0.6), fill=(150, 98, 66)
    )
    user.profile_picture.save(
        "picture.webp", ContentFile(encode_profile_picture(image))
    )


def _seed_comments(
    site: Site, course: Course, built: Built, org: Organisation
) -> list[str]:
    """Comment on every kind of anchor, then edit Reading so its comments
    report a change and one of them loses its text. Returns output lines."""
    megan = _ensure_user(site, PICTURE_AUTHOR_EMAIL, "Megan", "Fourie")
    _give_picture(megan)
    sipho = _ensure_user(site, INITIALS_AUTHOR_EMAIL, "Sipho", "Khumalo")
    tag = ContentComment.Tag
    survey = cast(Form, built.items["Feedback survey"].child)
    survey_page = FormPage._base_manager.get(form=survey, order=0)
    welcome = cast(Topic, built.items["Welcome"].child)
    reading = cast(Topic, built.items["Reading"].child)

    on_course = _comment(
        course,
        None,
        "The price needs to match the new brochure.",
        megan,
        org,
        days_ago=25,
    )
    _comment(
        course,
        None,
        "Add an example of feedback like this.",
        sipho,
        org,
        selected=("", "Give feedback that a colleague can act on", ""),
        days_ago=19,
    )
    _comment(
        course,
        welcome,
        "Nice work",
        megan,
        org,
        selected=(
            "",
            "Welcome to the Professional Communication course.",
            " This topic",
        ),
        days_ago=23,
    )
    _comment(
        course,
        welcome,
        "Learners will not know this word. Say 'activities'.",
        sipho,
        org,
        selected=("This topic shows the ", "widgets", " you will meet in the lessons."),
        tags=[tag.UNCLEAR, tag.URGENT],
        days_ago=3,
    )
    _comment(
        course,
        reading,
        "Show a before and after here.",
        megan,
        org,
        selected=(
            "In a message to a customer, say ",
            "the main point first",
            " and add the detail after it.",
        ),
        days_ago=12,
    )
    _comment(
        course,
        reading,
        "This sentence says nothing yet.",
        sipho,
        org,
        selected=("", "Some reading for the course.", " Put the main point first."),
        tags=[tag.UNCLEAR],
        days_ago=5,
    )
    asked = _comment(
        course,
        reading,
        "Say how to ask a customer for something.",
        sipho,
        org,
        days_ago=17,
    )
    _comment(course, survey, "Shorten the survey.", megan, org, days_ago=15)
    _comment(
        course,
        survey_page,
        "Ask for the month only.",
        sipho,
        org,
        selected=("", "When did you finish?", ""),
        days_ago=10,
    )
    _comment(
        course,
        cast(Form, built.items["Module quiz"].child),
        "A comparison can help too, so check the marking.",
        megan,
        org,
        selected=("", "Which of these make feedback easier to act on?", ""),
        tags=[tag.ERROR],
        days_ago=6,
    )
    _comment(
        course,
        cast(Topic, built.items["Writing a formal letter"].child),
        "Learners should read the new topic now.",
        sipho,
        org,
        selected=("", "Open a formal letter with the full postal address.", ""),
        tags=[tag.OUTDATED],
        days_ago=33,
    )

    for author, text in (
        (sipho, "I will ask for the new price list."),
        (megan, "Thanks, tell me when you have it."),
    ):
        add_reply(comment=on_course, text=text, author=author, organisation=org)

    reading.content = reading.content.replace(
        "Some reading for the course.",
        "These two habits make a message easy to act on.",
    )
    reading.save(update_fields=["content"])

    maintainer = _ensure_user(site, MAINTAINER_EMAIL, "Nomvula", "Dube")
    assign_site_role(maintainer, "content_maintainer", site=site)
    site_admin = _ensure_user(site, SITE_ADMIN_EMAIL, "Pieter", "Botha")
    assign_site_role(site_admin, "site_admin", site=site)

    resolve_comment(
        comment=asked,
        note="Added the line on what you need and by when.",
        changed_by=maintainer,
    )
    resolved = _comment(
        course, welcome, "The intro repeats itself.", sipho, org, days_ago=21
    )
    resolve_comment(
        comment=resolved, note="Cut the second paragraph.", changed_by=maintainer
    )
    reopened = _comment(
        course, welcome, "Link to the style guide.", megan, org, days_ago=9
    )
    resolve_comment(comment=reopened, note="Linked.", changed_by=maintainer)
    reopen_comment(comment=reopened, changed_by=site_admin, note="The link is broken.")
    quiz_comment = _comment(
        course,
        cast(Form, built.items["Module quiz"].child),
        "Question two has two correct answers.",
        sipho,
        org,
        days_ago=14,
    )
    resolve_comment(comment=quiz_comment, note="Marking fixed.", changed_by=site_admin)
    for days, text in AGED_COMMENTS.items():
        _comment(course, None, text, megan, org, days_ago=days)
    return [
        f"On the course: one with no selection ({on_course.pk}, two replies), one on a "
        "learning outcome",
        "On Welcome: two on phrases close together",
        "On Reading: one on a repeated phrase, one whose text was edited away",
        "One each on the survey, its first page, the quiz and 'Writing a formal letter' (retired)",
        f"By {PICTURE_AUTHOR_EMAIL} (picture) and {INITIALS_AUTHOR_EMAIL} (initials)",
        "One resolved on Reading, on Welcome and on the quiz, one reopened on Welcome, "
        f"and comments on the course aged {', '.join(map(str, AGED_COMMENTS))} days",
        f"Content maintainer {MAINTAINER_EMAIL}, site admin {SITE_ADMIN_EMAIL}",
    ]


def _course(site: Site, title: str, slug: str, **fields: object) -> Course:
    return cast(
        Course,
        CourseFactory(
            title=title,
            slug=slug,
            file_path=f"{slug}/course.md",
            visibility=CourseVisibility.PUBLISHED,
            site=site,
            **fields,
        ),
    )


def _rich_fields(category: CourseCategory) -> dict[str, object]:
    return {
        "subtitle": "Writing and speaking clearly at work",
        "description": "How to give feedback, write clearly and keep conversations at work productive.",
        "content": (
            "This course helps you communicate **clearly** with colleagues and customers.\n\n"
            "It covers topics, parts, a quiz and a survey."
        ),
        "dashboard_category": category,
        "difficulty": DifficultyLevel.INTERMEDIATE,
        "estimated_duration": timedelta(hours=1, minutes=30),
        "time_limit_days": 90,
        "learning_outcomes": [
            "Structure a message so the reader knows what to do next",
            "Give feedback that a colleague can act on",
        ],
    }


@click.command()
@seed_site_name_option()
def command(site_name: str) -> None:
    """Seed the course content preview scenario."""
    site = Site.objects.get(name=site_name)
    _pin_current_site(site)
    with _site_context(site), transaction.atomic():
        _purge(site)

        home_org = ensure_your_brand_organisation(site)
        other_org = ensure_northwind_logistics(site)
        home_cohort = _ensure_cohort(site, home_org, DEMODEV_COHORT)
        other_cohort = _ensure_cohort(site, other_org, OTHER_ORG_COHORT)

        category = CourseCategory._base_manager.filter(
            site=site, slug=CATEGORY_SLUG
        ).first()
        if category is None:
            category = cast(
                CourseCategory,
                CourseCategoryFactory(
                    title="Workplace Skills", slug=CATEGORY_SLUG, site=site
                ),
            )

        _ensure_files(site)

        preview = _course(
            site,
            "Professional Communication",
            PREVIEW_SLUG,
            price_kind=PriceKind.FIXED,
            price_amount=Decimal("49.00"),
            price_currency="USD",
            **_rich_fields(category),
        )
        preview.categories.add(category)
        preview.organisations.set([home_org])
        preview.shared_with.set([other_org])
        preview_built = _build_outline(site, preview)
        _add_review_content(site, preview, preview_built)
        comment_lines = _seed_comments(site, preview, preview_built, home_org)

        empty = _course(site, "Customer Service Essentials", EMPTY_SLUG)

        draft = _course(
            site,
            "Professional Communication Redesign",
            DRAFT_SLUG,
            table_of_contents_in_development=True,
            **_rich_fields(category),
        )
        draft.categories.add(category)
        draft_built = _build_outline(site, draft)

        other = _course(
            site,
            "Warehouse Safety Basics",
            OTHER_SLUG,
            subtitle="Belongs to Northwind Logistics only",
            audience=CourseAudience.ORGANISATION_LEARNERS,
        )
        other.organisations.set([other_org])
        other_topic = _topic(
            site,
            OTHER_SLUG,
            "01_loading_bay_rules",
            "Loading bay rules",
            "Only Northwind Logistics sees this.",
        )
        other_item = _place(site, other, other_topic, 0)

        for course in (preview, empty, draft):
            CohortCourseRegistrationFactory(
                cohort=home_cohort, course=course, site=site
            )
        CohortCourseRegistrationFactory(cohort=other_cohort, course=other, site=site)

        learner = _ensure_user(site, LEARNER_EMAIL, "Thando", "Mabaso")
        _ensure_member(site, home_cohort, learner)
        other_learner = _ensure_user(site, OTHER_LEARNER_EMAIL, "Lindiwe", "Dlamini")
        _ensure_member(site, other_cohort, other_learner)

    for email, first, last, org in (
        (OTHER_EDUCATOR_EMAIL, "Anika", "Jansen", other_org),
        (PICTURE_AUTHOR_EMAIL, "Megan", "Fourie", home_org),
    ):
        call_command(
            "qa_create_single_org_educator",
            "--site",
            site_name,
            "--organisation-slug",
            org.slug,
            "--email",
            email,
            "--first-name",
            first,
            "--last-name",
            last,
            "--password",
            PASSWORD,
        )

    other_educator = User.objects.get(email=OTHER_EDUCATOR_EMAIL)
    northwind_comment = _comment(
        preview,
        cast(Topic, preview_built.items["Welcome"].child),
        "Add a short summary for Northwind drivers.",
        other_educator,
        other_org,
        days_ago=2,
    )
    comment_lines.append(
        f"Comment on Welcome by {OTHER_EDUCATOR_EMAIL} (Northwind): {northwind_comment.pk}"
    )

    click.secho("\n--- Course content preview ---", fg="cyan", bold=True)
    click.echo(f"Site: {site.name} ({site.domain}) [id {site.pk}]")
    click.echo(
        f"Organisations: {home_org.slug} [{home_org.pk}], {other_org.slug} [{other_org.pk}]"
    )
    click.echo(
        f"Cohorts: {home_cohort.name} [{home_cohort.pk}], {other_cohort.name} [{other_cohort.pk}]"
    )
    for course in (preview, empty, draft, other):
        click.echo(f"Course '{course.title}': pk {course.pk} slug {course.slug}")
    for label, built in (("Preview", preview_built), ("Draft", draft_built)):
        for title, item in built.items.items():
            click.echo(f"  {label} item '{title}': {item.pk}")
    click.echo(f"  Northwind item 'Loading bay rules': {other_item.pk}")
    click.echo(
        "New rows: topic 'Writing a formal letter' (retired), part 'Style guide' with topic "
        "'Style rules' (reference part), content comments:"
    )
    for line in comment_lines:
        click.echo(f"  {line}")
    for course in (preview, empty, draft):
        click.echo(f"URL: /educator/organisations/{home_org.slug}/courses/{course.pk}")
    click.echo(
        f"Users (password {PASSWORD}): {LEARNER_EMAIL}, {OTHER_EDUCATOR_EMAIL}, "
        f"{OTHER_LEARNER_EMAIL}, {PICTURE_AUTHOR_EMAIL}"
    )
