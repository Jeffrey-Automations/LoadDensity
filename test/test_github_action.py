"""The composite action in ``action.yml``: its run step has to see the records of the test it ran."""

import json
import os
import re
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[1]


def _run_step(action_file: Path, fail_on_error: str) -> subprocess.CompletedProcess:
    step = _ROOT.joinpath("action.yml").read_text(encoding="utf-8").split("- name: Run LoadDensity", 1)[1]
    script = textwrap.dedent(re.search(r"python - <<'PY'\n(.*?)\n\s*PY\b", step, re.S).group(1))
    return subprocess.run(
        [sys.executable, "-"], input=script, capture_output=True, text=True, encoding="utf-8", timeout=60, check=False,
        cwd=action_file.parent,
        env={**os.environ, "PYTHONPATH": str(_ROOT), "PYTHONUTF8": "1", "LD_ACTION_FILE": str(action_file),
             "LD_FAIL_ON_ERROR": fail_on_error})


@pytest.mark.parametrize("fail_on_error, rules, code", [
    ("true", [], 1),
    ("false", [], 0),
    ("false", [{"type": "failure_rate", "value": 0.5}], 1),
])
def test_failed_requests_are_annotated_and_decide_the_job(tmp_path, fail_on_error, rules, code):
    action_file = tmp_path / "action.json"
    action_file.write_text(json.dumps({"load_density": [
        ["LD_install_network_conditioner", {"loss_rate": 1.0}],
        ["LD_start_test", {
            "engine": "asyncio", "user_detail_dict": {"user": "http_user", "host": "http://127.0.0.1:9"},
            "user_count": 1, "spawn_rate": 1, "test_time": 0.3,
            "tasks": [{"method": "get", "request_url": "/", "name": "home", "think_time": 0.05}]}],
        ["LD_assert_sla", {"rules": rules}],
    ]}), encoding="utf-8")
    result = _run_step(action_file, fail_on_error)
    assert result.returncode == code, result.stderr
    assert "::error" in result.stdout
    assert "home" in result.stdout
