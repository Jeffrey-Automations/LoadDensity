"""When a distributed run may start and when a worker counts as lost; the same settings for both engines."""

import math
from collections.abc import Mapping
from dataclasses import dataclass
from enum import Enum


class WorkerState(str, Enum):
    """Public worker lifecycle states."""

    CONNECTING = "connecting"
    READY = "ready"
    RUNNING = "running"
    LOST = "lost"
    STOPPED = "stopped"


@dataclass(frozen=True)
class DistributedConfig:
    """Worker health policy; Locust rounds the lost timeout to whole heartbeat intervals."""

    startup_timeout: float = 60.0
    heartbeat_interval: float = 5.0
    lost_timeout: float = 15.0
    startup_policy: str = "fail"
    expected_workers: int = 0

    @classmethod
    def from_options(cls, options: Mapping[str, object]) -> "DistributedConfig":
        """Validate settings before constructing or binding a runner."""
        times = [options.get(name, default) for name, default in (
            ("worker_startup_timeout", 60), ("worker_heartbeat_interval", 5), ("worker_lost_timeout", 15))]
        if any(isinstance(value, bool) or not isinstance(value, (int, float)) for value in times):
            raise ValueError("worker timeouts and heartbeat interval must be positive finite numbers")
        if any(not math.isfinite(value) or value <= 0 for value in times):
            raise ValueError("worker timeouts and heartbeat interval must be positive finite numbers")
        if times[2] <= times[1]:
            raise ValueError("worker_lost_timeout must be greater than worker_heartbeat_interval")
        policy = options.get("worker_startup_policy", "fail")
        if policy not in ("fail", "degraded"):
            raise ValueError("worker_startup_policy must be fail or degraded")
        count = options.get("expected_workers", 0)
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("expected_workers must be a nonnegative integer")
        return cls(*map(float, times), policy, count)
