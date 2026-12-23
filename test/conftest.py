"""Fixtures that several test modules share."""

import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

_SERVER = Path(__file__).resolve().parent / "smoke" / "server.py"


@pytest.fixture
def server_port(tmp_path):
    """Serve from another process: other tests import Locust, which patches the threads of this one."""
    ready = tmp_path / "ready.json"
    process = subprocess.Popen([sys.executable, str(_SERVER), str(ready)])
    try:
        deadline = time.monotonic() + 20
        while not (ready.exists() and ready.read_text(encoding="utf-8")) and time.monotonic() < deadline:
            time.sleep(0.05)
        yield json.loads(ready.read_text(encoding="utf-8"))["port"]
    finally:
        process.kill()
        process.wait(timeout=10)
