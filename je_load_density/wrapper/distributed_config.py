"""Scoped Locust process heartbeat settings."""
import math
from threading import Lock

from locust import runners

from je_load_density.utils.reliability.worker_policy import DistributedConfig


class NativeHeartbeatScope:
    """Share matching native timing settings and restore them after the last runner closes.

    Locust exposes heartbeat constants at module scope, not per environment. Configurations
    cannot differ while distributed environments coexist within one process.
    """

    _lock = Lock()
    _active = 0
    _timing = None
    _previous = None

    def __init__(self, config: DistributedConfig) -> None:
        self._released = False
        timing = (config.heartbeat_interval, max(0, math.ceil(config.lost_timeout / config.heartbeat_interval) - 2))
        with self._lock:
            if self._active and self._timing != timing:
                raise ValueError("conflicting Locust heartbeat settings in the same process")
            cls = type(self)
            if not cls._active:
                cls._previous = (runners.HEARTBEAT_INTERVAL, runners.HEARTBEAT_LIVENESS)
                runners.HEARTBEAT_INTERVAL, runners.HEARTBEAT_LIVENESS = timing
                cls._timing = timing
            cls._active += 1

    def close(self) -> None:
        """Release once; a second cleanup leaves another environment's settings intact."""
        with self._lock:
            if self._released:
                return
            self._released = True
            cls = type(self)
            cls._active -= 1
            if not cls._active:
                runners.HEARTBEAT_INTERVAL, runners.HEARTBEAT_LIVENESS = cls._previous
                cls._timing = cls._previous = None
