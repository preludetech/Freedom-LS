import uuid
from dataclasses import dataclass

from django import template
from django.contrib.messages.storage.base import Message
from django.http import HttpRequest

from freedom_ls.base.middleware import CALLOUT_TAGS

register = template.Library()


@dataclass(frozen=True)
class ToastStyle:
    """How one severity of toast looks and which live region announces it."""

    severity: str
    region: str
    icon: str
    icon_class: str


_TOAST_STYLES = {
    "error": ToastStyle("error", "assertive", "error", "text-error"),
    "warning": ToastStyle("warning", "polite", "warning", "text-warning"),
    "success": ToastStyle("success", "polite", "success", "text-success"),
    "debug": ToastStyle("debug", "polite", "info", "text-muted"),
    "info": ToastStyle("info", "polite", "info", "text-primary"),
}


@register.simple_tag
def unique_id(prefix: str = "id") -> str:
    """Generate a unique ID for use in HTML elements.

    Usage: {% unique_id "modal-title" as my_id %}
    Then use {{ my_id }} in id= and aria-labelledby= attributes.
    """
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


@register.simple_tag
def toast_uid() -> str:
    """Generate a unique hex id used as the DOM id for a toast element.

    Usage: {% toast_uid as uid %}
    Then use {{ uid }} in id="toast-{{ uid }}".
    """
    return uuid.uuid4().hex


@register.simple_tag
def toast_style(message_or_severity: Message | str) -> ToastStyle:
    """The style of the toast for a message, or for a severity name.

    A message takes the first of error, warning, success and debug found among
    its tags; any other message is info.

    Usage: {% toast_style message as style %}
    """
    if isinstance(message_or_severity, str):
        return _TOAST_STYLES.get(message_or_severity, _TOAST_STYLES["info"])
    tags = set(message_or_severity.tags.split())
    for severity in ("error", "warning", "success", "debug"):
        if severity in tags:
            return _TOAST_STYLES[severity]
    return _TOAST_STYLES["info"]


@register.simple_tag
def toast_styles() -> list[ToastStyle]:
    """The style of every toast severity, for the cards page JS can raise.

    Usage: {% toast_styles as styles %}
    """
    return list(_TOAST_STYLES.values())


@register.simple_tag(takes_context=True)
def canonical_url(context: template.Context) -> str:
    """Absolute URL for the current page, with the query string stripped.

    Usage: {% canonical_url as canonical_url %}

    Returns an empty string when the template is rendered without a request.
    """
    request: HttpRequest | None = context.get("request")
    if request is None:
        return ""
    return request.build_absolute_uri(request.path)


@register.filter
def is_callout_message(message: Message) -> bool:
    """A message a page shows as a callout, so the toast stack leaves it out."""
    return bool(CALLOUT_TAGS & set(message.tags.split()))


@register.filter
def callout_title(message: Message) -> str:
    """The first line of a callout message, or "" when the message is one line.

    A Django message holds one string, so a callout's title travels as its first line.
    """
    title, separator, _ = message.message.partition("\n")
    return title if separator else ""


@register.filter
def callout_body(message: Message) -> str:
    """The text after a callout message's first line, or the whole message when it has one line."""
    _, separator, body = message.message.partition("\n")
    return body if separator else message.message
