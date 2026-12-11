"""Exceptions shared across FLS apps."""

from django.core.exceptions import PermissionDenied


class ClientIPUnavailable(PermissionDenied):
    """The configured client IP header is missing or is not one valid address.

    A PermissionDenied, so code that catches that keeps working, and a
    subclass, so the 403 handler can explain the cause.
    """
