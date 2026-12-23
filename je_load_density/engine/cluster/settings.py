"""The options of a distributed run on the asyncio engine."""

import ipaddress
import os
import socket
from dataclasses import dataclass
from typing import Any
from uuid import uuid4

from je_load_density.utils.reliability.worker_policy import DistributedConfig

# The name of the variable, not a token.
TOKEN_VARIABLE = "LOAD_DENSITY_CLUSTER_TOKEN"  # noqa: S105  # nosec B105
_POLICY = ("expected_workers", "worker_startup_timeout", "worker_heartbeat_interval", "worker_lost_timeout",
           "worker_startup_policy")


@dataclass(frozen=True)
class ClusterSettings:
    """Where the master listens, how both sides prove who they are, and when a worker is lost."""

    mode: str
    host: str
    port: int
    token: str
    worker_id: str
    policy: DistributedConfig


def take_settings(options: dict[str, Any]) -> ClusterSettings | None:
    """Take the distributed options out of a run's ``options``; return ``None`` for a local run."""
    mode = options.pop("runner_mode", "local")
    if mode == "local":
        return None
    if mode not in ("master", "worker"):
        raise ValueError("runner_mode must be local, master or worker")
    master = options.pop("master_bind_host", "127.0.0.1"), options.pop("master_bind_port", 5557)
    worker = options.pop("master_host", "127.0.0.1"), options.pop("master_port", 5557)
    host, port = master if mode == "master" else worker
    token = options.pop("cluster_token", None) or os.environ.get(TOKEN_VARIABLE, "")
    worker_id = options.pop("worker_id", None) or f"{socket.gethostname()}-{uuid4().hex[:8]}"
    policy = DistributedConfig.from_options({key: options.pop(key) for key in _POLICY if key in options})
    if not all(isinstance(value, str) and value for value in (host, worker_id)) or len(worker_id) > 200:
        raise ValueError("The master's host and worker_id must be non-empty strings")
    if not isinstance(token, str):
        raise ValueError("cluster_token must be a string")
    if isinstance(port, bool) or not isinstance(port, int) or not 0 <= port <= 65535:
        raise ValueError("The master's port must be a number from 0 to 65535")
    if mode == "master" and not token and not _is_loopback(host):
        raise ValueError(f"A master that other machines can reach needs a cluster_token or {TOKEN_VARIABLE}")
    return ClusterSettings(mode, host, port, token, worker_id, policy)


def _is_loopback(host: str) -> bool:
    try:
        return host == "localhost" or ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False
