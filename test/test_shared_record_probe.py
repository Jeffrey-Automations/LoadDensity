"""The cross-project probe reports every way in which the runners' records differ."""

import copy
import importlib
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:1/ok"
RECORD = {"request_method": "GET", "request_url": URL, "protocol": "http", "status_code": 200,
          "outcome": "passed", "start_time": 1.0, "response_time_ms": 2.0}


@pytest.fixture
def probe(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "test" / "smoke"))
    return importlib.import_module("shared_record_probe")


def _records(**changes):
    changed = {**copy.deepcopy(RECORD), "run_id": "b", **changes}
    return {"apitestka": {**RECORD, "run_id": "a"}, "locust": changed}


def test_equal_records_have_no_problems(probe):
    assert probe.compare(_records(), URL, 200) == []


@pytest.mark.parametrize("changes, expected", [
    ({"status_code": "200"}, "locust says status_code='200', expected 200"),
    ({"outcome": "failed"}, "locust says outcome='failed', expected 'passed'"),
    ({"extra": 1}, r"apitestka has no \['extra'\]"),
    ({"response_time_ms": None}, "locust did not measure the request"),
    ({"run_id": "a"}, "runners share a run_id"),
])
def test_a_difference_is_reported(probe, changes, expected):
    problems = probe.compare(_records(**changes), URL, 200)
    assert len(problems) == 1
    assert re.search(expected, problems[0])


def test_refused_connection_must_have_no_status(probe):
    records = _records(status_code=0, outcome="failed")
    records["apitestka"].update(status_code=None, outcome="failed")
    assert probe.compare(records, URL, None) == [f"{URL}: locust says status_code=0, expected None"]


def test_ci_installs_both_wheels_and_runs_the_probe():
    workflow = (ROOT / ".github" / "workflows" / "extras.yml").read_text(encoding="utf-8")
    job = workflow[workflow.index("\n  shared-records:"):]
    lock = job.index("--require-hashes --only-binary :all: -r .github/requirements/cross-project.txt")
    assert lock < job.index("dist/*.whl") < job.index("shared_record_probe.py")
    assert "je-api-testka==" in (ROOT / ".github/requirements/cross-project.txt").read_text(encoding="utf-8")
