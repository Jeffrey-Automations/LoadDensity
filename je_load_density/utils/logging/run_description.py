"""Describe a run in the log without its values, which can hold credentials."""

from collections.abc import Mapping
from typing import Any


def _task_count(tasks: Any) -> int:
    if isinstance(tasks, Mapping) and isinstance(tasks.get("tasks"), (list, Mapping)):
        tasks = tasks["tasks"]
    return len(tasks) if isinstance(tasks, (list, tuple, Mapping)) else 0


def describe_run(user_detail: Mapping[str, Any], options: Mapping[str, Any]) -> str:
    """Name the user type, how many tasks there are and which options were given.

    Tasks, connection settings and variables carry tokens, passwords and request bodies, so
    only option names are returned, never what they were set to.
    """
    entries = user_detail.get("users")
    entries = [entry for entry in entries if isinstance(entry, Mapping)] if isinstance(entries, list) else [user_detail]
    users = "+".join(str(entry.get("user", "fast_http_user")) for entry in entries)
    tasks = _task_count(options.get("tasks")) + sum(_task_count(entry.get("tasks")) for entry in entries)
    names = sorted({*user_detail, *options} - {"user", "users", "tasks"})
    return f"user={users}, tasks={tasks}, options=[{', '.join(names)}]"
