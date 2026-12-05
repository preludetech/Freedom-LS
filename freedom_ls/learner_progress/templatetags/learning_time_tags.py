from django import template

from freedom_ls.learner_progress.learning_time import learning_duration_text

register = template.Library()

register.filter("learning_duration_text", learning_duration_text)
