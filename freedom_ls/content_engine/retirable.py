"""The models a content save can retire.

Imports the content models from their own modules, not from the models package:
models/content_repos.py imports this module while that package is still loading.
"""

from django.db.models import Model

from freedom_ls.content_engine.models.articles import Article
from freedom_ls.content_engine.models.courses import Course, CourseCategory, CoursePart
from freedom_ls.content_engine.models.files import File
from freedom_ls.content_engine.models.topics import Activity, Topic
from freedom_ls.form_engine.models import (
    Form,
    FormContent,
    FormPage,
    FormQuestion,
    QuestionOption,
)

# Every model a save can retire, in the order the count line names them.
RETIRABLE_MODELS: tuple[type[Model], ...] = (
    Course,
    CoursePart,
    Topic,
    Activity,
    Article,
    Form,
    FormPage,
    FormContent,
    FormQuestion,
    QuestionOption,
    CourseCategory,
    File,
)
