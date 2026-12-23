"""Scheduler independent messages exchanged with the desktop worker."""

import json
from itertools import chain
from typing import Any

from je_load_density.utils.test_record.run_state import RunState, safe_name
from je_load_density.utils.test_record.window_statistics import (
    finite_number,
    latency_mean,
    latency_windows,
    percentile,
    recent_records,
)

MAX_RECORDS = 200
KEPT_FAILURES = 50
MAX_FRAME_BYTES = 131072
_WINDOWS = 120


def encode_frame(kind: str, **fields: Any) -> str:
    """Retain the newest complete request rows within the reader's UTF-8 byte bound."""
    message = {"type": kind, **fields}
    if kind == "snapshot":
        data = dict(message["data"])
        records = data["records"]
        data["records"] = []
        message["data"] = data
        baseline = json.dumps(message, allow_nan=False) + "\n"
        budget = MAX_FRAME_BYTES - len(baseline.encode("utf-8"))
        retained = []
        for record in reversed(records):
            encoded = json.dumps(record, allow_nan=False)
            cost = len(encoded.encode("utf-8")) + (2 if retained else 0)
            if cost > budget:
                break
            retained.append(record)
            budget -= cost
        data["records"] = list(reversed(retained))
    frame = json.dumps(message, allow_nan=False) + "\n"
    if len(frame.encode("utf-8")) > MAX_FRAME_BYTES:
        raise ValueError("GUI message metadata exceeds the frame byte limit")
    return frame


def _record(record: dict, failed: bool) -> dict:
    status = finite_number(record.get("status_code"))
    return {"name": safe_name(record.get("name") or record.get("test_url")), "failed": failed,
            "status": int(status) if status else None,
            "start_time": finite_number(record.get("start_time")),
            "response_time_ms": finite_number(record.get("response_time_ms"))}


def make_snapshot(success: list, failures: list, *, users: int = 0, elapsed: float = 1,
                  start_time: float | None = None, end_time: float | None = None,
                  totals: dict | None = None, run: RunState | None = None) -> dict:
    """Keep cumulative totals while bounding the transported, credential free request tail.

    The tail keeps up to ``KEPT_FAILURES`` failures, however many requests succeeded since.

    ``totals`` is the record store's ``live_summary()``. With it, the cost of a snapshot no longer
    grows with the run, because ``success`` and ``failures`` are read for recent requests only.
    ``run`` is passed on as it is.
    """
    if totals is None:
        summary = _summary(success, failures)
    else:
        latency = totals["latency_overall"]
        summary = {"requests": totals["totals"]["requests"], "failures": totals["totals"]["failures"],
                   "failure_rate": totals["totals"]["failure_rate"],
                   **{key: latency[key] for key in ("mean_ms", "p50_ms", "p95_ms", "p99_ms")}}
    if run is not None:
        users = run["users"]
    summary.update(users=users, rps=summary["requests"] / max(elapsed, 0.001))
    timed, timed_failures = success, failures
    if totals is not None and end_time is not None:
        since = max(start_time or 0, end_time - _WINDOWS - 1)
        timed, timed_failures = recent_records(success, since), recent_records(failures, since)
    return {"summary": summary, "records": _tail(success, failures), "run": run, "time": end_time,
            "windows": _windows(timed, timed_failures, start_time, end_time)}


def _tail(success: list, failures: list) -> list[dict]:
    kept = max(min(len(failures), KEPT_FAILURES), MAX_RECORDS - len(success))
    failed = [_record(row, True) for row in failures[-kept:]] if kept else []
    room = MAX_RECORDS - len(failed)
    succeeded = [_record(row, False) for row in success[-room:]] if room else []
    return sorted([*succeeded, *failed], key=lambda row: row["start_time"] or 0)


def _windows(success: list, failures: list, start: float | None, end: float | None) -> list[dict]:
    """Add the rate of failed requests to each window."""
    windows = latency_windows(chain(success, failures), start=start, end=end, max_buckets=_WINDOWS)
    failed = {window["start_time"]: window["rps"] for window in
              latency_windows(failures, start=start, end=end, max_buckets=_WINDOWS)} if failures else {}
    return [{**window, "failed_rps": failed.get(window["start_time"], 0.0)} for window in windows]


def _summary(success: list, failures: list) -> dict:
    latencies = [value for record in chain(success, failures)
                 if (value := finite_number(record.get("response_time_ms"))) is not None and value >= 0]
    count = len(success) + len(failures)
    return {"requests": count, "failures": len(failures), "failure_rate": len(failures) / max(count, 1),
            "mean_ms": latency_mean(latencies), "p50_ms": percentile(latencies, 50),
            "p95_ms": percentile(latencies, 95), "p99_ms": percentile(latencies, 99)}
