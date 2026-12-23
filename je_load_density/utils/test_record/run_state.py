"""What the running test looks like now, for the web dashboard and the desktop window."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, TypedDict
from urllib.parse import urljoin, urlsplit, urlunsplit

_SHOWN_TARGETS = 3
_URL_FIELDS = ("request_url", "url", "endpoint", "target")


class RunState(TypedDict):
    """One run; ``state`` is starting, running, completed, cancelled, aborted or failed."""

    engine: str
    mode: str
    state: str
    target: str
    users: int
    target_users: int
    elapsed_seconds: float
    planned_seconds: float | None
    workers: dict[str, str]
    health: str | None
    reason: str | None


_lock = threading.Lock()
_active: list[Callable[[], RunState]] = []
_last: RunState | None = None
_target: ContextVar[str | None] = ContextVar("load_density_run_target", default=None)


@contextmanager
def tracked_run(describe: Callable[[], RunState]) -> Iterator[None]:
    """Show a run to :func:`run_state` for its whole life, and its final state afterwards.

    ``describe`` may be called from another thread. A run that ends with an error counts as failed,
    unless ``describe`` already names another end.
    """
    global _last
    name = _target.get()

    def named() -> RunState:
        state = describe()
        return {**state, "target": name} if name else state

    with _lock:
        _active.append(named)
    failed = True
    try:
        yield
        failed = False
    finally:
        final = named()
        if failed and final["state"] in {"starting", "running", "completed"}:
            final["state"] = "failed"
        with _lock:
            _active.remove(named)
            _last = final


def run_state() -> RunState | None:
    """Return the run that started last, also after its end; ``None`` before the first run."""
    with _lock:
        describe = _active[-1] if _active else None
        if describe is None:
            return _last
    return describe()


@contextmanager
def target_name(name: str) -> Iterator[None]:
    """Name the target of the runs that start in this block."""
    token = _target.set(name)
    try:
        yield
    finally:
        _target.reset(token)


def safe_name(value: object) -> str:
    """Remove URL credentials, query strings and fragments from display names."""
    text = str(value or "request")
    try:
        parts = urlsplit(text)
        if parts.netloc:
            text = urlunsplit((parts.scheme, parts.netloc.rsplit("@", 1)[-1], parts.path, "", ""))
        elif text.startswith(("/", "./", "../")):
            text = parts.path
    except ValueError:
        return "request"
    return text[:500]


def name_targets(workloads: Iterable[tuple[str, Iterable[Any]]], resolve: Callable[[str], str | None]) -> str:
    """Name the hosts that users reach, given each user type's base address and tasks.

    ``resolve`` fills in variables, or returns ``None`` when a value is only known per request.
    """
    hosts: dict[str, None] = {}
    for base, tasks in workloads:
        urls = [urljoin(base, url) for task in tasks if isinstance(task, Mapping)
                if isinstance(url := next(filter(None, map(task.get, _URL_FIELDS)), None), str)]
        for url in urls or [base]:
            if url and (known := resolve(url)):
                hosts.setdefault(_host(known))
    names = list(hosts)
    hidden = len(names) - _SHOWN_TARGETS
    return ", ".join(names[:_SHOWN_TARGETS]) + (f" (+{hidden})" if hidden > 0 else "")


def _host(url: str) -> str:
    try:
        parts = urlsplit(url)
    except ValueError:
        return "request"
    return safe_name(f"{parts.scheme}://{parts.netloc}" if parts.netloc else url)
