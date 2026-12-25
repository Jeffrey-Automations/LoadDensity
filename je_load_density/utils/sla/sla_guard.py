"""Check SLA rules while a test runs and stop it once they stay broken."""

import collections
import threading
import time
from collections.abc import Iterable
from typing import Any

from je_load_density.utils.generate_report.generate_summary_report import build_summary
from je_load_density.utils.reliability.run_control import (
    RequestSample,
    RunAbortedError,
    abort_active_runs,
    install_guard,
    remove_guard,
)
from je_load_density.utils.sla.sla_gates import evaluate_sla

_LIVE_RULES = frozenset({"latency_p50", "latency_p90", "latency_p95", "latency_p99", "latency_mean", "failure_rate"})
_FIXED_SCOPE = frozenset({"latency_mean", "failure_rate"})
_CHECK_SECONDS = 1.0


class SlaBreachError(RunAbortedError):
    """Raised when SLA rules stay broken during a run."""


def _checked_rules(rules: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    checked = [dict(rule) for rule in rules]
    if not checked:
        raise ValueError("an SLA guard needs at least one rule")
    for rule in checked:
        if rule.get("type") not in _LIVE_RULES:
            raise ValueError(f"rule type {rule.get('type')!r} cannot be judged while a test runs; "
                             f"choose from {sorted(_LIVE_RULES)}")
        if (rule["type"] == "latency_mean") != bool(rule.get("name")) and rule["type"] in _FIXED_SCOPE:
            raise ValueError("latency_mean needs the name of one endpoint and failure_rate takes none")
        if rule.get("value") is None:
            raise ValueError("an SLA rule needs a value")
    return checked


class SlaGuard:
    """Judge the requests of the last ``window_seconds`` once a second.

    The run stops after ``breaches`` checks in a row fail, so one slow moment does not end it.
    Nothing is judged during the first ``grace_seconds`` or on fewer than ``min_samples`` requests.
    """

    def __init__(self, rules: Iterable[dict[str, Any]], window_seconds: float = 30.0, min_samples: int = 50,
                 grace_seconds: float = 0.0, breaches: int = 3) -> None:
        if window_seconds <= 0 or grace_seconds < 0 or min_samples < 1 or breaches < 1:
            raise ValueError("window_seconds, min_samples and breaches must be positive, grace_seconds not negative")
        self.rules = _checked_rules(rules)
        self.window_seconds = window_seconds
        self.min_samples = min_samples
        self.grace_seconds = grace_seconds
        self.breaches = breaches
        self._lock = threading.Lock()
        self.reset()

    def reset(self) -> None:
        """Start a run with an empty window and a new grace period."""
        with self._lock:
            self._samples: collections.deque[tuple[float, RequestSample]] = collections.deque()
            self._broken = 0
            self._started = time.monotonic()
            self._next_check = self._started + max(self.grace_seconds, _CHECK_SECONDS)

    def observe(self, samples: Iterable[RequestSample], now: float | None = None) -> None:
        """Take in finished requests and run the check when it is due."""
        now = time.monotonic() if now is None else now
        with self._lock:
            self._samples.extend((now, sample) for sample in samples)
            if now < self._next_check:
                return
            self._next_check = now + _CHECK_SECONDS
            while self._samples and self._samples[0][0] < now - self.window_seconds:
                self._samples.popleft()
            window = [sample for _time, sample in self._samples]
        self._judge(window)

    def _judge(self, window: list[RequestSample]) -> None:
        if len(window) < self.min_samples:
            return
        broken = [result["reason"] for result in evaluate_sla(self.rules, _window_summary(window))
                  if not result["passed"] and result["actual"] is not None]
        self._broken = self._broken + 1 if broken else 0
        if self._broken >= self.breaches:
            self._broken = 0
            abort_active_runs(SlaBreachError(
                f"SLA broken in {self.breaches} checks in a row: {'; '.join(broken)}"))


def _window_summary(window: list[RequestSample]) -> dict[str, Any]:
    records = ([], [])
    for sample in window:
        records[sample.failed].append({"name": sample.name, "response_time_ms": sample.latency_ms})
    return build_summary(*records)


_installed: SlaGuard | None = None


def install_sla_guard(rules: Iterable[dict[str, Any]], window_seconds: float = 30.0, min_samples: int = 50,
                      grace_seconds: float = 0.0, breaches: int = 3) -> SlaGuard:
    """Stop later runs that break ``rules``, which take the same form as ``evaluate_sla``'s.

    ``start_test`` then raises :class:`SlaBreachError`. Installing again replaces the guard.
    """
    global _installed
    guard = SlaGuard(rules, window_seconds, min_samples, grace_seconds, breaches)
    uninstall_sla_guard()
    install_guard(guard)
    _installed = guard
    return guard


def uninstall_sla_guard() -> None:
    """Remove the guard; without one this does nothing."""
    global _installed
    if _installed is not None:
        remove_guard(_installed)
    _installed = None
