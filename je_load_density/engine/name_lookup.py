"""Host name lookups for asyncio in a process where gevent replaced ``threading``."""

import asyncio
import socket
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any


def threads_are_greenlets() -> bool:
    """Tell whether gevent replaced ``threading``: such a thread never runs while asyncio owns the process."""
    monkey = sys.modules.get("gevent.monkey")
    return monkey is not None and monkey.is_module_patched("threading")


async def getaddrinfo_inline(host: Any, port: Any, **options: int) -> list:
    """``loop.getaddrinfo`` resolved in the calling thread instead of the loop's thread pool.

    ``options`` are the ``family``, ``type``, ``proto`` and ``flags`` keywords the loop passes.
    """
    return socket.getaddrinfo(host, port, **options)


@contextmanager
def usable_name_lookup(loop: asyncio.AbstractEventLoop) -> Iterator[None]:
    """Resolve names in the calling thread while in this scope, if the loop's thread pool cannot run.

    Once Locust was used in a process, a lookup through the pool never returns and the run never ends.
    """
    if not threads_are_greenlets():
        yield
        return
    pooled = loop.getaddrinfo
    loop.getaddrinfo = getaddrinfo_inline  # type: ignore[method-assign]
    try:
        yield
    finally:
        loop.getaddrinfo = pooled  # type: ignore[method-assign]
