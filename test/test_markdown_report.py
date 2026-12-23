"""The Markdown report shows a run without letting its data become markup."""

import pytest

from je_load_density.utils.executor.action_executor import Executor
from je_load_density.utils.generate_report.generate_markdown_report import (
    build_markdown_report,
    generate_markdown_report,
)
from je_load_density.utils.notifier.gitlab import build_gitlab_mr_note
from je_load_density.utils.test_record.test_record_class import test_record_instance


@pytest.fixture(autouse=True)
def records(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("TEST_PIONEER_ARTIFACT_DIR", raising=False)
    monkeypatch.delenv("GITHUB_STEP_SUMMARY", raising=False)
    test_record_instance.clear_records()
    yield
    test_record_instance.clear_records()


def _add(name="home", latency=100.0, start=0.0, error=None):
    test_record_instance.add({"name": name, "response_time_ms": latency, "start_time": start, "error": error},
                             successful=error is None)


def _cells(text, first):
    """Return the cells of the only table row that starts with ``first``."""
    rows = [line for line in text.splitlines() if line.startswith(f"| {first} |")]
    assert len(rows) == 1, text
    return [cell.strip() for cell in rows[0].strip("|").split(" | ")]


def test_totals_and_rate_come_from_the_records():
    for second in range(9):
        _add(start=100.0 + second)
    _add(start=109.0, latency=1000.0, error="HTTP 500")
    text = build_markdown_report(title="Nightly")
    assert text.startswith("### Nightly\n\n| metric | value |\n| --- | --- |\n")
    assert _cells(text, "requests")[1] == "10"
    assert _cells(text, "failure rate")[1] == "10.00%"
    assert _cells(text, "requests per second")[1] == "1.0"
    assert _cells(text, "`home`") == ["`home`", "9", "100 ms", "100 ms", "100 ms", "100 ms"]


def test_endpoints_are_listed_slowest_first():
    _add("fast", 5.0)
    _add("slow", 500.0)
    text = build_markdown_report()
    assert text.index("`slow`") < text.index("`fast`")


def test_sla_results_name_the_broken_rule():
    _add(latency=900.0)
    text = build_markdown_report(rules=[
        {"type": "latency_p95", "value": 500}, {"type": "failure_rate", "value": 0.1},
        {"type": "latency_p95", "name": "missing", "value": 1}])
    assert "**SLA: 2 of 3 rules failed**" in text
    assert "| ❌ | `latency_p95` | `all requests` | lte 500 | 900 |" in text
    assert "| ✅ | `failure_rate` | `all requests` | lte 0.1 | 0 |" in text
    assert "| ❌ | `latency_p95` | `missing` | lte 1 | metric not available in summary |" in text


def test_similar_errors_are_grouped():
    for port in (5001, 5002, 5003):
        _add(error=f"connection to {port} refused")
    _add(error="HTTP 503")
    text = build_markdown_report()
    assert _cells(text, "3") == ["3", "`connection to 5001 refused`", "`home`"]
    assert _cells(text, "1")[1] == "`HTTP 503`"


def test_data_from_the_target_cannot_become_markup():
    _add(name="a|b\n| x | <img src=x> `@team`", error="bad `code` @all | [link](http://evil)\n# heading")
    _add(name="a|b\n| x | <img src=x> `@team`")
    text = build_markdown_report(title="*bold* @all <b>")
    assert "\n# heading" not in text
    assert "`a\\|b \\| x \\| <img src=x> '@team'`" in text
    assert "`bad 'code' @all \\| [link](http://evil) # heading`" in text
    assert text.startswith("### \\*bold\\* &#64;all &lt;b>\n")


def test_long_lists_say_how_much_is_left_out():
    for index in range(60):
        _add(f"endpoint-{index}")
    for letter in "abcdefghijkl":
        _add(error=f"error {letter}")
    text = build_markdown_report()
    assert "10 more endpoints not shown." in text
    assert "2 more kinds of error not shown." in text


def test_empty_run_still_renders():
    text = build_markdown_report()
    assert _cells(text, "requests")[1] == "0"
    assert "per second" not in text


def test_dropped_arrivals_are_shown():
    summary = {"totals": {"requests": 5}, "arrivals": {"started": 5, "dropped": 7}}
    assert _cells(build_markdown_report(summary), "requests not sent, all users busy")[1] == "7"


def test_report_is_written_and_appended_to_the_job_summary(tmp_path, monkeypatch):
    job_summary = tmp_path / "job.md"
    job_summary.write_text("before\n", encoding="utf-8")
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(job_summary))
    _add()
    path = generate_markdown_report("report")
    assert path == "report.md"
    assert job_summary.read_text(encoding="utf-8") == "before\n"
    generate_markdown_report("report", github_step_summary=True)
    written = (tmp_path / "report.md").read_text(encoding="utf-8")
    assert job_summary.read_text(encoding="utf-8") == f"before\n{written}\n"


def test_missing_job_summary_does_not_fail_the_report(tmp_path):
    Executor().execute_action([["LD_generate_markdown_report", {"report_name": "r", "github_step_summary": True}]])
    assert (tmp_path / "r.md").exists()


def test_gitlab_note_lists_the_endpoints_of_the_given_summary_only():
    _add(error="from another run")
    note = build_gitlab_mr_note({"totals": {"requests": 3}, "per_name": {"/a": {"count": 3, "p95_ms": 7}}})
    assert _cells(note, "`/a`")[1] == "3"
    assert "another run" not in note
