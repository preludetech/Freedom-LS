"""Template filters for the presence rule."""

from __future__ import annotations

from django import template

from freedom_ls.learner_interface.presence import presence_duration_text

register = template.Library()

register.filter("presence_duration_text", presence_duration_text)
