"""How another app adds a panel to an educator interface page."""

from __future__ import annotations

from panel_framework.panels import Panel

from django.core.exceptions import ImproperlyConfigured

__all__ = ["contribute_panel"]


def contribute_panel(stack: type[Panel], name: str, panel: type[Panel]) -> None:
    """Add another app's panel to a host stack, after the stack's own panels.

    The name is the panel's URL segment, so it must never change once shipped. Call it
    from AppConfig.ready(), which runs before system checks read the stack's children.
    """
    if name in stack.children:
        raise ImproperlyConfigured(
            f"{stack.__name__} already has a panel called {name!r}."
        )
    stack.children[name] = panel
