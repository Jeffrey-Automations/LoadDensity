"""Check that installed APITestka and LoadDensity wheels describe the same requests the same way.

Each runner works in a process of its own, because importing Locust patches the standard library. The parent
validates every exported record with ActionCore and compares their fields and measurements.
"""

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from threading import Thread
from typing import Any

PROCESS_TIMEOUT_SECONDS = 60
LOAD_SECONDS = 4  # Windows takes two seconds to report a refused connection
Record = dict[str, Any]


def _task(url: str) -> dict[str, Any]:
    return {"method": "get", "request_url": url, "name": "probe", "timeout": 5}


def run_apitestka(url: str) -> str:
    """Send one functional request."""
    from je_action_core.request_context import RunContext, use_run_context
    from je_api_testka import test_api_method_requests

    context = RunContext(source="apitestka", phase="functional", engine="requests")
    with use_run_context(context):
        test_api_method_requests("get", url, result_check_dict={"status_code": 200})
    return context.to_json()


def run_asyncio(url: str) -> str:
    """Send requests from one asyncio user."""
    import asyncio

    from je_action_core.request_context import RunContext

    from je_load_density.engine.asyncio_engine import run_async_load

    context = RunContext(source="loaddensity", phase="load", engine="asyncio")
    asyncio.run(run_async_load([_task(url)], users=1, duration_seconds=LOAD_SECONDS, run_context=context))
    return context.to_json()


def run_locust(url: str) -> str:
    """Send requests from one Locust user."""
    from je_load_density import start_test  # patches I/O, so it comes before anything that opens sockets
    from je_load_density.utils.test_record.run_context import RunContext

    context = RunContext(source="loaddensity", phase="load", engine="locust")
    start_test({"user": "http_user"}, user_count=1, spawn_rate=1, test_time=LOAD_SECONDS, preflight=False,
               tasks=[_task(url)], run_context=context)
    return context.to_json()


RUNNERS: dict[str, Callable[[str], str]] = {
    "apitestka": run_apitestka, "asyncio": run_asyncio, "locust": run_locust,
}


def _first_record(runner: str, url: str, directory: Path) -> Record:
    """Run ``runner`` in a new process and return its first record, after validating all of them."""
    from je_action_core.request_record import validate_request_record

    output = directory / f"{runner}.json"
    # Security audit: Current interpreter runs this file with a RUNNERS key and a loopback URL as argv, no shell.
    # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit.dangerous-subprocess-use-audit
    completed = subprocess.run(
        [sys.executable, str(Path(__file__).resolve()), "--runner", runner, "--url", url, "--output", str(output)],
        capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=directory, check=False,
        timeout=PROCESS_TIMEOUT_SECONDS, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    if completed.returncode != 0:
        raise RuntimeError(f"{runner} failed for {url}:\n{completed.stdout}{completed.stderr}")
    records = [validate_request_record(record) for record in json.loads(output.read_text(encoding="utf-8"))]
    if not records:
        raise RuntimeError(f"{runner} recorded nothing for {url}")
    return records[0]


def compare(records: dict[str, Record], url: str, status: int | None) -> list[str]:
    """Return what differs between the runners' records of one request, empty when they agree."""
    problems = []
    fields = {runner: set(record) for runner, record in records.items()}
    everywhere = set.union(*fields.values())
    problems.extend(f"{url}: {runner} has no {sorted(everywhere - present)}"
                    for runner, present in fields.items() if present != everywhere)
    expected = {"request_method": "GET", "request_url": url, "protocol": "http", "status_code": status,
                "outcome": "passed" if status == 200 else "failed"}
    for runner, record in records.items():
        problems.extend(f"{url}: {runner} says {field}={record.get(field)!r}, expected {value!r}"
                        for field, value in expected.items() if record.get(field) != value)
        if record.get("start_time") is None or record.get("response_time_ms") is None:
            problems.append(f"{url}: {runner} did not measure the request")
    if len({record["run_id"] for record in records.values()}) != len(records):
        problems.append(f"{url}: runners share a run_id")
    return problems


def _closed_port() -> int:
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        return listener.getsockname()[1]


def check_all() -> list[str]:
    """Compare the runners on a success, an HTTP error and a refused connection."""
    from http.server import ThreadingHTTPServer

    from server import Handler

    problems = []
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, \
            tempfile.TemporaryDirectory(prefix="shared-records-") as directory:
        Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}"
        cases = [(f"{base}/ok", 200), (f"{base}/fail", 500), (f"http://127.0.0.1:{_closed_port()}/ok", None)]
        for url, status in cases:
            records = {runner: _first_record(runner, url, Path(directory)) for runner in RUNNERS}
            problems.extend(compare(records, url, status))
        server.shutdown()
    return problems


def main() -> int:
    """Run one runner for the parent process, or the whole comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runner", choices=sorted(RUNNERS))
    parser.add_argument("--url")
    parser.add_argument("--output", type=Path)
    arguments = parser.parse_args()
    if arguments.runner:
        arguments.output.write_text(RUNNERS[arguments.runner](arguments.url), encoding="utf-8")
        return 0
    problems = check_all()
    print("\n".join(problems) or "APITestka and LoadDensity records agree")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
