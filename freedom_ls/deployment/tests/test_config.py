"""Tests for the deployment app's declared settings and how they bound each other."""

from __future__ import annotations

from freedom_ls.deployment.config import config
from freedom_ls.deployment.worker import (
    HEARTBEAT_TICK_SECONDS,
    WATCHDOG_POLL_SECONDS,
)


def _longest_a_task_can_run() -> int:
    """The true ceiling on a task's life, in seconds.

    The worker holds the heartbeat up for WORKER_MAX_TASK_SECONDS, then lets it go
    stale over WORKER_HEARTBEAT_MAX_AGE_SECONDS, and the watchdog still has to come
    round to notice.
    """
    return (
        config.WORKER_MAX_TASK_SECONDS
        + config.WORKER_HEARTBEAT_MAX_AGE_SECONDS
        + WATCHDOG_POLL_SECONDS
    )


class TestWorkerHeartbeatBounds:
    def test_heartbeat_tick_is_well_inside_the_heartbeat_window(self) -> None:
        # The ticker holds the heartbeat up during a task. Tick slower than the
        # window and it cannot, so the watchdog kills the worker mid-task anyway.
        assert HEARTBEAT_TICK_SECONDS < config.WORKER_HEARTBEAT_MAX_AGE_SECONDS


class TestHousekeepingBounds:
    def test_housekeeping_heartbeat_path_is_not_the_workers(self) -> None:
        # On one file shared with the worker, a daily sweep would keep a dead
        # worker's heartbeat fresh.
        assert config.HOUSEKEEPING_HEARTBEAT_PATH != config.WORKER_HEARTBEAT_PATH

    def test_orphaned_task_window_clears_the_longest_a_task_can_run(self) -> None:
        # Below it, the sweep closes rows a live worker is still inside. The bound
        # is not the heartbeat window alone: the worker holds the heartbeat up for
        # the whole of WORKER_MAX_TASK_SECONDS first.
        assert (
            _longest_a_task_can_run()
            <= config.HOUSEKEEPING_ORPHANED_TASK_MAX_AGE_SECONDS
        )

    def test_orphaned_report_window_clears_the_longest_a_task_can_run(self) -> None:
        # Same reasoning, for the render rather than the row that scheduled it.
        assert (
            _longest_a_task_can_run()
            <= config.HOUSEKEEPING_ORPHANED_REPORT_MAX_AGE_SECONDS
        )
