"""
One-liner benchmark CLI::

    loaddensity bench https://api/x --rps 100 --duration 30
    loaddensity bench https://api/x --users 50 --duration 30 --http2
"""

import argparse
import asyncio
import json
import math
import sys
from typing import List, Optional


def _build_tasks(url: str, method: str, body: Optional[str]) -> List[dict]:
    task = {"method": method, "request_url": url}
    if body:
        try:
            task["json"] = json.loads(body)
        except json.JSONDecodeError:
            task["json"] = body
    return [task]


def add_arguments(parser: argparse.ArgumentParser) -> None:
    """Declare the bench options, shared by this module and ``python -m je_load_density bench``."""
    parser.add_argument("url")
    parser.add_argument("--method", default="get")
    parser.add_argument("--body", default=None)
    parser.add_argument("--rps", type=float, default=None,
                        help="start this many requests per second, however slowly the target answers")
    parser.add_argument("--users", type=int, default=None,
                        help="concurrent users (default 10; with --rps, the most that may be busy at once, "
                             "by default enough for answers that take one second)")
    parser.add_argument("--duration", type=float, default=10.0)
    parser.add_argument("--http2", action="store_true")
    parser.add_argument("--max-in-flight", type=int, default=None)
    parser.add_argument("--no-preflight", dest="preflight", action="store_false",
                        help="start without first checking that the target can be reached")


def parse_args(argv: List[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="loaddensity bench")
    add_arguments(parser)
    return parser.parse_args(argv)


def _load(args: argparse.Namespace) -> dict:
    if args.rps is None:
        return {"users": 10 if args.users is None else args.users}
    users = max(10, math.ceil(args.rps)) if args.users is None else args.users
    return {"users": users, "load_shape": "arrival_rate", "shape_config": {"rate": args.rps}}


def run(args: argparse.Namespace) -> int:
    """Print the summary; return 1 when the target is unreachable or no request succeeded."""
    from je_load_density.engine.asyncio_engine import run_async_load
    from je_load_density.utils.reliability.preflight import PreflightError, Workload, preflight

    tasks = _build_tasks(args.url, args.method, args.body)
    try:
        preflight(args.preflight, [Workload("async_http_user", tasks)], engine="asyncio")
    except PreflightError as error:
        print(error, file=sys.stderr)
        return 1
    result = asyncio.run(
        run_async_load(
            tasks=tasks,
            duration_seconds=args.duration,
            http2=args.http2,
            max_in_flight=args.max_in_flight,
            **_load(args),
        )
    )
    summary = result["summary"]
    print(json.dumps(summary, indent=2))
    dropped = summary.get("arrivals", {}).get("dropped", 0)
    if dropped:
        print(f"{dropped} requests were not sent because every user was busy; raise --users.", file=sys.stderr)
    if not summary["totals"]["successes"]:
        print("No request succeeded.", file=sys.stderr)
        return 1
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    return run(parse_args(argv if argv is not None else sys.argv[1:]))


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
