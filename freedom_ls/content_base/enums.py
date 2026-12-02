from django.db import models


class PresenceExit(models.TextChoices):
    DASHBOARD = "dashboard", "Dashboard"
    LOGOUT = "logout", "Sign out"
