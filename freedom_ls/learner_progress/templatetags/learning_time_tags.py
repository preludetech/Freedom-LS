from django import template

from freedom_ls.learner_progress.learning_time import (
    learning_duration_text,
    learning_time_left_text,
)

register = template.Library()

register.filter("learning_duration_text", learning_duration_text)
register.filter("learning_time_left_text", learning_time_left_text)
