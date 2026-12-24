"""Records in other apps that show a learner's account is used elsewhere.

An organisation admin may change a learner's account only while nothing outside
their organisation uses it. `queries.account_used_elsewhere` knows the records
of this app and the apps below it. An app above it (one holding course
applications, say) registers its own here from its `AppConfig.ready()`, so this
app never imports it.
"""

from collections.abc import Callable

from django.db.models import Q

from freedom_ls.learner_management.models import Learner

#: Given a learner, a condition on User that holds while the account is used
#: outside the learner's organisation.
AccountUse = Callable[[Learner], Q]

_uses: list[AccountUse] = []


def register_account_use(use: AccountUse) -> None:
    """Add a condition that counts as the account being used elsewhere."""
    if use not in _uses:
        _uses.append(use)


def registered_account_uses(learner: Learner) -> list[Q]:
    """Every registered condition, for this learner."""
    return [use(learner) for use in _uses]
