# Answers: better-error-messages

Asked by `/sdd:start` before the spec was written.

- Q: When an email verification link has expired, should FLS send a new email automatically or show a "Send me a new link" button? → A: Show a button to resend. The page explains the link expired, and nothing is sent until the person asks, so an old link clicked repeatedly does not send email after email. (asked up front)
- Q: `get_client_ip` refuses the request (403) when the trusted proxy IP header is missing or malformed. Which callers should carry on without an IP instead? → A: Consent records only. Signup consent stores a null IP and goes ahead; django-axes login lockouts still refuse, so a misconfigured proxy cannot bypass brute-force protection. (asked up front)
- Q: When the CSRF token has expired on an HTMX form, what should the learner see? → A: An inline message on the page telling them to refresh, keeping what they typed visible so they can copy it. Plain (non-HTMX) form posts get a friendly full error page. (asked up front)
- Q: How should FLS detect that cookies are blocked? → A: Only when CSRF fails: use Django's failure reason (CSRF cookie not set) to show cookie-specific instructions. No up-front JavaScript check. (asked up front)
