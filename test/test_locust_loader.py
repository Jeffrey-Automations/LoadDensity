"""Locust is loaded in processes of their own, because pytest has already loaded it here."""

import os
import subprocess  # nosec B404 - runs a fixed interpreter and code of this file
import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).parents[1]
_USE_TLS = "import ssl, urllib3.util.ssl_ as used; used.create_urllib3_context(); ssl.create_default_context()"


def _run(code, **variables):
    result = subprocess.run([sys.executable, "-c", code], cwd=_ROOT, timeout=100,
                            capture_output=True, text=True, check=False, env={**os.environ, **variables})
    assert result.returncode == 0, result.stderr
    return result.stdout + result.stderr


@pytest.mark.parametrize("load", [
    "from je_load_density import create_env",
    "from je_load_density import TaskSet",
    "from je_load_density import build_load_shape\nbuild_load_shape('stages', {'stages': []})",
    "from je_load_density import start_test\nstart_test({'user': 'http_user'}, 1, 1, 0, tasks=[])",
])
def test_locust_loads_after_an_http_library(load):
    output = _run(f"import requests\n{load}\nimport sys\nassert 'locust' in sys.modules\n{_USE_TLS}")
    assert "Monkey-patching ssl" not in output


def test_locust_that_leaves_the_modules_alone_still_does():
    _run("from je_load_density.utils.load_shapes.locust_loader import load_locust\nload_locust()\n"
         "from gevent import monkey\nassert not monkey.is_module_patched('ssl')", LOCUST_SKIP_MONKEY_PATCH="1")


def test_only_the_named_exports_load_locust():
    _run("import importlib, sys, je_load_density as package\n"
         "for module in {module for module, _ in package._EXPORTS.values()} - package._LOCUST_MODULES:\n"
         "    importlib.import_module(module)\n"
         "    assert 'locust' not in sys.modules, module")
