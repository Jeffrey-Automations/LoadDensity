"""Run ``threaded_sessions.py`` where no Locust is loaded, and check that they refuse a process where it is."""

import os
import subprocess  # nosec B404 - runs pytest with a fixed interpreter and file
import sys
from pathlib import Path

import pytest

from je_load_density.engine.protocols import session_class

TESTS = Path(__file__).with_name("threaded_sessions.py")


def test_sessions_with_threads_work_in_a_process_without_locust():
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", str(TESTS)],
        cwd=TESTS.parents[1], capture_output=True, text=True, timeout=120, check=False,
        env={**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"})  # Locust is a plugin of pytest
    assert result.returncode == 0, result.stdout + result.stderr


def test_sessions_with_threads_refuse_a_process_with_locust():
    pytest.importorskip("ldap3")
    pytest.importorskip("locust")
    session = session_class("ldap_user")
    with pytest.raises(RuntimeError, match="in a process of its own"):
        session.check_installed()
