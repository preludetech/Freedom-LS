"""What a disturbance does to a quiz sitting at a placement."""

from __future__ import annotations

from dataclasses import dataclass

from freedom_ls.form_engine.enums import Disturbance


@dataclass(frozen=True)
class DisturbanceRule:
    """The outcome of a disturbance (auto-fail or auto-mark) and the presence
    timeout the placement is configured with."""

    outcome: Disturbance
    timeout_seconds: int
