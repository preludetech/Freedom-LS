"""Form value enumerations, kept free of model imports.

`scoring` and `submissions` need these but must not pull in `models`, or
importing either module before `form_engine.models` raises ImportError.
"""

from django.db import models
from django.utils.translation import gettext_lazy as _


class QuestionType(models.TextChoices):
    """Question type enumeration."""

    MULTIPLE_CHOICE = "multiple_choice", _("Multiple Choice")
    CHECKBOXES = "checkboxes", _("Checkboxes")
    SHORT_TEXT = "short_text", _("Short Text")
    LONG_TEXT = "long_text", _("Long Text")
    NUMBER = "number", _("Number")
    FILE_UPLOAD = "file_upload", _("File upload")
    DATE = "date", _("Date")
    TIME = "time", _("Time")
    EMAIL = "email", _("Email")
    URL = "url", _("URL")
    PHONE = "phone", _("Phone")
    DROPDOWN = "dropdown", _("Dropdown")


# Free-text questions carry no QuestionOption rows, so anything that reasons
# about selected or correct options has to treat them separately. DROPDOWN
# stays out: it carries QuestionOption rows and writes selected_options,
# exactly like MULTIPLE_CHOICE.
FREE_TEXT_QUESTION_TYPES = frozenset(
    {
        QuestionType.SHORT_TEXT,
        QuestionType.LONG_TEXT,
        QuestionType.NUMBER,
        QuestionType.DATE,
        QuestionType.TIME,
        QuestionType.EMAIL,
        QuestionType.URL,
        QuestionType.PHONE,
    }
)

# Option questions store their answer as selected QuestionOption rows, not text.
OPTION_QUESTION_TYPES = frozenset(
    {QuestionType.MULTIPLE_CHOICE, QuestionType.DROPDOWN, QuestionType.CHECKBOXES}
)


class CompletionReason(models.TextChoices):
    """Why a sitting was completed."""

    LEARNER_SUBMITTED = "learner_submitted", _("Learner submitted")
    TIME_EXPIRED = "time_expired", _("Time ran out")
    COURSE_RESTARTED = "course_restarted", _("Course restarted")


class FormStrategy(models.TextChoices):
    """Form strategy enumeration."""

    CATEGORY_VALUE_SUM = "CATEGORY_VALUE_SUM", _("Category Value Sum")
    QUIZ = "QUIZ", _("Quiz")
    UNSCORED = "UNSCORED", _("Unscored")


class Disturbance(models.TextChoices):
    """What happens to a quiz sitting the learner left without submitting."""

    NONE = "none", _("None")
    AUTO_FAIL = "auto_fail", _("Auto-fail")
    AUTO_MARK = "auto_mark", _("Auto-mark")
