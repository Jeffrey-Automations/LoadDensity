"""Host names resolve in a process where gevent replaced the threads of asyncio's pool."""

import asyncio
import os
import subprocess
import sys
from pathlib import Path

import pytest

from je_load_density.engine import name_lookup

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
def test_the_loop_gets_its_own_lookup_back(monkeypatch, patched):
    monkeypatch.setattr(name_lookup, "threads_are_greenlets", lambda: patched)

    async def lookups():
        loop = asyncio.get_running_loop()
        before = loop.getaddrinfo
        with name_lookup.usable_name_lookup(loop):
            during = loop.getaddrinfo
        return before == loop.getaddrinfo, during is name_lookup.getaddrinfo_inline

    assert asyncio.run(lookups()) == (True, patched)
