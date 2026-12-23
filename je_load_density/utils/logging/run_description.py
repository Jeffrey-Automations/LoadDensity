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
    names = sorted({*user_detail, *options} - {"user", "tasks"})
    return (f"user={user_detail.get('user', 'fast_http_user')}, tasks={_task_count(options.get('tasks'))}, "
            f"options=[{', '.join(names)}]")
