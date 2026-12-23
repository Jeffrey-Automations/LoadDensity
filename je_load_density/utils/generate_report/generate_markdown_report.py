"""Render a run as GitHub-flavoured Markdown for job summaries and merge request notes."""

import os
from collections.abc import Iterable, Mapping
from itertools import chain
from typing import Any

from je_load_density.utils.generate_report.generate_summary_report import build_summary
from je_load_density.utils.generate_report.report_path import report_path
from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.regression.error_clustering import cluster_errors
from je_load_density.utils.sla.sla_gates import evaluate_sla
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.utils.test_record.window_statistics import finite_number, sample_time

GITHUB_SUMMARY_VARIABLE = "GITHUB_STEP_SUMMARY"
_MAX_CLUSTERS = 10
_MAX_NAMES = 50
_MAX_TEXT = 200


def build_markdown_report(summary: Mapping[str, Any] | None = None, title: str = "LoadDensity run",
                          rules: Iterable[Mapping[str, Any]] | None = None) -> str:
    """Return totals, SLA results, endpoints and grouped errors as Markdown tables.

    With a ``summary``, only what it holds is rendered; the request rate and the errors come from
    this process's records. ``rules`` are SLA rules as in ``evaluate_sla``.
    """
    own_run = summary is None
    summary = build_summary() if summary is None else summary
    sections = [
        f"### {_plain(title)}",
        _totals(summary, _requests_per_second() if own_run else None),
        _sla([] if rules is None else evaluate_sla(rules, summary)),
        _endpoints(summary.get("per_name") or {}),
        _errors(cluster_errors() if own_run else []),
    ]
    return "\n\n".join(section for section in sections if section) + "\n"


def generate_markdown_report(report_name: str = "loaddensity-report", title: str = "LoadDensity run",
                             rules: Iterable[Mapping[str, Any]] | None = None,
                             github_step_summary: bool = False) -> str:
    """Write ``<report_name>.md`` and return its path.

    ``github_step_summary`` also appends the report to the summary page of the GitHub Actions job,
    through the file that the runner names in ``GITHUB_STEP_SUMMARY``.
    """
    text = build_markdown_report(title=title, rules=rules)
    path = report_path(f"{report_name}.md")
    with open(path, "w", encoding="utf-8") as report:
        report.write(text)
    if github_step_summary:
        _append_job_summary(text)
    return path


def _append_job_summary(text: str) -> None:
    target = os.environ.get(GITHUB_SUMMARY_VARIABLE)
    if not target:
        load_density_logger.warning(f"{GITHUB_SUMMARY_VARIABLE} is not set, so there is no job summary to add to")
        return
    with open(target, "a", encoding="utf-8") as job_summary:
        job_summary.write(f"{text}\n")


def _requests_per_second() -> float | None:
    """Rate over the kept records, from the first start to the last end; ``None`` when unknown."""
    first, last, count = float("inf"), float("-inf"), 0
    for record in chain(test_record_instance.test_record_list, test_record_instance.error_record_list):
        started = sample_time(record)
        if started is None:
            continue
        count += 1
        first = min(first, started)
        last = max(last, started + (finite_number(record.get("response_time_ms")) or 0.0) / 1000)
    return count / (last - first) if count and last > first else None


def _totals(summary: Mapping[str, Any], rate: float | None) -> str:
    totals, latency = summary.get("totals") or {}, summary.get("latency_overall") or {}
    rows = [
        ("requests", f"{totals.get('requests', 0):,}"),
        ("failures", f"{totals.get('failures', 0):,}"),
        ("failure rate", f"{totals.get('failure_rate', 0):.2%}"),
    ]
    if rate is not None:
        rows.append(("requests per second", f"{rate:,.1f}"))
    rows.extend((f"{name} latency", _milliseconds(latency.get(f"{name}_ms"))) for name in ("p50", "p95", "p99"))
    arrivals = summary.get("arrivals")
    if arrivals:
        rows.append(("requests not sent, all users busy", f"{arrivals.get('dropped', 0):,}"))
    return _table(("metric", "value"), rows)


def _sla(results: list[dict[str, Any]]) -> str:
    if not results:
        return ""
    failed = sum(not result["passed"] for result in results)
    verdict = f"{failed} of {len(results)} rules failed" if failed else f"all {len(results)} rules passed"
    rows = [
        ("✅" if result["passed"] else "❌", _code(result["rule"].get("type", "")),
         _code(result["rule"].get("name") or "all requests"),
         _plain(f"{result['rule'].get('op', 'lte')} {result['rule'].get('value')}"),
         _plain(result["reason"]) if result["actual"] is None else f"{result['actual']:.4g}")
        for result in results
    ]
    return f"**SLA: {verdict}**\n\n" + _table(("", "rule", "requests", "limit", "measured"), rows)


def _endpoints(per_name: Mapping[str, Mapping[str, Any]]) -> str:
    if not per_name:
        return ""
    slowest = sorted(per_name.items(), key=lambda item: item[1].get("p95_ms") or 0, reverse=True)
    rows = [(_code(name), f"{values.get('count', 0):,}",
             *(_milliseconds(values.get(f"{key}_ms")) for key in ("mean", "p50", "p95", "p99")))
            for name, values in slowest[:_MAX_NAMES]]
    table = _table(("successful requests, slowest first", "count", "mean", "p50", "p95", "p99"), rows)
    return table + _left_out(len(slowest) - _MAX_NAMES, "endpoints")


def _errors(clusters: list[dict[str, Any]]) -> str:
    if not clusters:
        return ""
    rows = [(f"{cluster['count']:,}", _code(cluster["samples"][0]),
             ", ".join(_code(name) for name in cluster["names"][:3]))
            for cluster in clusters[:_MAX_CLUSTERS]]
    table = _table(("failures", "example", "requests"), rows)
    return table + _left_out(len(clusters) - _MAX_CLUSTERS, "kinds of error")


def _left_out(count: int, what: str) -> str:
    return f"\n\n{count} more {what} not shown." if count > 0 else ""


def _table(header: tuple, rows: Iterable[tuple]) -> str:
    lines = [header, tuple("---" for _ in header), *rows]
    return "\n".join(f"| {' | '.join(cells)} |" for cells in lines)


def _milliseconds(value: Any) -> str:
    number = finite_number(value)
    return "–" if number is None else f"{number:,.0f} ms"


def _one_line(value: Any) -> str:
    text = " ".join(str(value).split())
    return text if len(text) <= _MAX_TEXT else f"{text[:_MAX_TEXT]}…"


def _code(value: Any) -> str:
    """Show text from the target or the script literally: no markup, links or mentions."""
    text = _one_line(value).replace("`", "'").replace("|", "\\|")
    return f"`{text}`" if text else ""


def _plain(value: Any) -> str:
    """Escape what would start markup or a mention in running text."""
    text = _one_line(value)
    for character in "\\`*_[]|#":
        text = text.replace(character, f"\\{character}")
    return text.replace("&", "&amp;").replace("<", "&lt;").replace("@", "&#64;")
