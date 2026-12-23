"""Work for asyncio's thread pool is done in a process where gevent replaced the pool's threads."""

import asyncio
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from je_load_density.engine import thread_pool

ROOT = Path(__file__).resolve().parents[1]
_SWITCH_ENGINES = """
import sys
from je_load_density.engine.entrypoints import start_test
import locust  # patches the threads that asyncio would look names up with
tasks = [{"method": "get", "request_url": sys.argv[1]}]
result = start_test({"user": "http_user"}, 1, 1, 3, tasks=tasks, engine="asyncio")
print("successes", result["summary"]["totals"]["successes"] > 0)
"""


def test_asyncio_engine_reaches_a_host_name_after_locust_was_imported(server_port, tmp_path):
    completed = subprocess.run(
        [sys.executable, "-c", _SWITCH_ENGINES, f"http://localhost:{server_port}/ok"],
        capture_output=True, text=True, timeout=60, check=False, cwd=tmp_path,
        env={**os.environ, "PYTHONPATH": str(ROOT)})
    assert "successes True" in completed.stdout, completed.stderr[-2000:]


@pytest.mark.parametrize("patched", [True, False])
def test_work_runs_in_the_calling_thread_only_where_the_pool_cannot(monkeypatch, patched):
    monkeypatch.setattr(thread_pool, "threads_are_greenlets", lambda: patched)

    async def work():
        loop = asyncio.get_running_loop()
        before = loop.run_in_executor
        with thread_pool.usable_thread_pool(loop):
            replaced = loop.run_in_executor != before
        return replaced, loop.run_in_executor == before

    assert asyncio.run(work()) == (patched, True)


def test_inline_work_returns_its_result_and_its_error():
    async def work():
        loop = asyncio.get_running_loop()
        assert await thread_pool.run_inline(loop, None, threading.get_ident) == threading.get_ident()
        with pytest.raises(ZeroDivisionError):
            await thread_pool.run_inline(loop, None, divmod, 1, 0)

    asyncio.run(work())
