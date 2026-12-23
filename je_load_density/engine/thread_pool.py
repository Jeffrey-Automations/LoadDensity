"""The thread pool of an asyncio loop in a process where gevent replaced ``threading``."""

import asyncio
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from functools import partial
from typing import Any


def threads_are_greenlets() -> bool:
    """Tell whether gevent replaced ``threading``: such a thread never runs while asyncio owns the process."""
    monkey = sys.modules.get("gevent.monkey")
    return monkey is not None and monkey.is_module_patched("threading")


def run_inline(loop: asyncio.AbstractEventLoop, _executor: Any, function: Callable[..., Any],
               *arguments: Any) -> asyncio.Future:
    """Do the work of ``loop.run_in_executor`` in the calling thread.

    What goes through the pool is short: host name lookups, TLS contexts, a client's connect.
    """
    future = loop.create_future()
    try:
        future.set_result(function(*arguments))
    except Exception as error:
        future.set_exception(error)
    return future


@contextmanager
def usable_thread_pool(loop: asyncio.AbstractEventLoop) -> Iterator[None]:
    """Work in the calling thread while in this scope, if the loop's thread pool cannot run.

    Once Locust was used in a process, a host name lookup through the pool never returns and the run never ends.
    """
    if not threads_are_greenlets():
        yield
        return
    pooled = loop.run_in_executor
    loop.run_in_executor = partial(run_inline, loop)  # type: ignore[method-assign]
    try:
        yield
    finally:
        loop.run_in_executor = pooled  # type: ignore[method-assign]
