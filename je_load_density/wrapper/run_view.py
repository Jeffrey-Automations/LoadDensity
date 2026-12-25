"""Describe a Locust run for the dashboard and the desktop window."""

import time
from typing import Optional

from locust.env import Environment

from je_load_density.utils.reliability.run_control import RunControl
from je_load_density.utils.test_record.run_state import RunState


def describe_locust_run(env: Environment, mode: str, control: RunControl, planned: Optional[float]) -> RunState:
    """Return the current state of ``env``, which :func:`cleanup_env` closes at the end."""
    runner = env.runner
    health = env.distributed_health.snapshot() if getattr(env, "distributed_health", None) is not None else {}
    started = runner.state not in ("ready", "missing") or env.load_density_closed
    hosts = dict.fromkeys(str(user.host) for user in env.user_classes if user.host)
    return {
        "engine": "locust",
        "mode": mode,
        "state": _state(env, control, started),
        "target": ", ".join(hosts),
        "users": runner.user_count,
        "target_users": runner.target_user_count,
        "elapsed_seconds": max(0.0, time.time() - env.stats.start_time) if started else 0.0,
        "planned_seconds": planned,
        "workers": health.get("workers", {}),
        "health": health.get("status"),
        "reason": health.get("reason"),
    }


def _state(env: Environment, control: RunControl, started: bool) -> str:
    if control.aborted:
        return "aborted"
    if env.cancellation_requested:
        return "cancelled"
    if env.load_density_closed:
        return "completed"
    return "running" if started else "starting"
