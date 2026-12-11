"""Where each layer of a flag's chain is read from.

The policy resolves chains in SQL over many candidate rows; the editing panels
resolve them in Python for one row. Both read the lookups declared here, so the
two readings cannot drift apart.
"""

from __future__ import annotations

from operator import attrgetter
from typing import Literal

from django.core.exceptions import ObjectDoesNotExist
from django.db.models import F, Model

from freedom_ls.learner_management.models import Cohort, Learner
from freedom_ls.messaging_policy.config import config
from freedom_ls.messaging_policy.models import SiteMessagingConfig
from freedom_ls.organisations.models import Organisation

__all__ = [
    "OWNER_LAYER_PATHS",
    "OwnerKind",
    "flag_of",
    "learner_layers",
    "owner_layer_expressions",
    "owner_layer_values",
]

type OwnerKind = Literal["cohort", "registration", "cohort_registration"]

#: The layers a join from each owner supplies, as lookups from that owner's row.
OWNER_LAYER_PATHS: dict[OwnerKind, dict[str, str]] = {
    "cohort": {"cohort": "messaging_config__{flag}"},
    "registration": {"registration": "messaging_config__{flag}"},
    "cohort_registration": {
        "registration": "messaging_config__{flag}",
        "cohort": "cohort__messaging_config__{flag}",
    },
}


def flag_of(owner: Learner | Organisation | Cohort, flag: str) -> str | None:
    """The stored flag on owner.messaging_config, or None when the row is missing."""
    try:
        # attrgetter because the reverse OneToOne is not on the owner's type.
        return str(getattr(attrgetter("messaging_config")(owner), flag))
    except ObjectDoesNotExist:
        return None


def learner_layers(
    learner: Learner, site_config: SiteMessagingConfig | None, flag: str
) -> dict[str, str | None]:
    """The layers that depend only on the learner row, read in Python."""
    return {
        "learner": flag_of(learner, flag),
        "organisation": flag_of(learner.organisation, flag),
        "site": getattr(site_config, flag) if site_config else None,
        "settings": config.MESSAGING_DEFAULT_FLAGS[flag],
    }


def owner_layer_expressions(kind: OwnerKind, flag: str) -> dict[str, F]:
    """The layers a join from an owner of `kind` supplies, as F expressions."""
    return {
        layer: F(path.format(flag=flag))
        for layer, path in OWNER_LAYER_PATHS[kind].items()
    }


def owner_layer_values(
    kind: OwnerKind, owner_row: Model, flag: str
) -> dict[str, str | None]:
    """The same lookups as owner_layer_expressions, followed in Python on a loaded
    row. A related row that does not exist reads as None, as the LEFT JOIN does."""
    values: dict[str, str | None] = {}
    for layer, path in OWNER_LAYER_PATHS[kind].items():
        try:
            value = attrgetter(path.format(flag=flag).replace("__", "."))(owner_row)
        except ObjectDoesNotExist:
            values[layer] = None
        else:
            values[layer] = str(value)
    return values
