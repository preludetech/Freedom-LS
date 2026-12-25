"""Tests for set_8bit_encoding.

The allauth adapter's own suite covers this through a real password-reset mail.
These pin the primitive directly, because the queueing email backend now applies
it to a message it rebuilt itself, with no adapter involved.
"""

from __future__ import annotations

import email.policy

from django.core.mail import EmailMultiAlternatives

from freedom_ls.mail.encoding import set_8bit_encoding

LONG_URL = "https://example.test/account/password/reset/key/" + "a" * 80 + "/"


def _message_with_long_url() -> EmailMultiAlternatives:
    message = EmailMultiAlternatives(
        subject="Reset your password",
        body=f"Follow this link: {LONG_URL}",
        from_email="noreply@example.test",
        to=["learner@example.test"],
    )
    message.attach_alternative(f'<a href="{LONG_URL}">Reset</a>', "text/html")
    return message


def _body_parts(mime_msg: object) -> list:
    return [
        part
        for part in mime_msg.walk()
        if part.get_content_type() in ("text/plain", "text/html")
    ]


def test_keeps_the_long_url_intact_in_8bit_text_parts() -> None:
    """Quoted-printable wraps past 76 chars with =\\n, which corrupts URLs."""
    message = _message_with_long_url()
    set_8bit_encoding(message)

    parts = _body_parts(message.message())

    encodings = {
        part.get_content_type(): part["Content-Transfer-Encoding"] for part in parts
    }
    assert encodings == {"text/plain": "8bit", "text/html": "8bit"}
    payloads = [part.get_payload() for part in parts]
    assert [payload for payload in payloads if LONG_URL not in payload] == []
    soft_breaks = ("=\n", "=\r\n")
    assert [p for p in payloads if any(mark in p for mark in soft_breaks)] == []


def test_forwards_the_policy_keyword() -> None:
    """Django's SMTP backend calls message(policy=...), so the patch must accept it."""
    message = _message_with_long_url()
    set_8bit_encoding(message)

    parts = _body_parts(message.message(policy=email.policy.SMTP))
    assert all(part["Content-Transfer-Encoding"] == "8bit" for part in parts)


def test_quoted_printable_is_what_happens_without_it() -> None:
    """The control: the patch is doing something, not passing a test that passes anyway."""
    parts = _body_parts(_message_with_long_url().message())

    assert parts
    assert any(
        part["Content-Transfer-Encoding"] == "quoted-printable" for part in parts
    )
