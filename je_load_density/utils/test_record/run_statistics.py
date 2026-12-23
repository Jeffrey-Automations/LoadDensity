"""Totals and latency percentiles of a run in a fixed amount of memory per request name."""

import math
from collections.abc import Mapping
from typing import Any

from je_load_density.utils.test_record.window_statistics import finite_number

_PERCENTILES = (50, 90, 95, 99)
_LOG_GROWTH = math.log(1.02)
_SMALLEST_MS = 0.001
_LARGEST_MS = 1e12


class LatencyHistogram:
    """Count latencies in buckets that grow by 2%, so a percentile is within 1% of the measured one.

    Between a microsecond and a day that is fewer than 1,300 buckets, and only used ones are stored.
    """

    def __init__(self) -> None:
        self.count = 0
        self.mean_ms = 0.0
        self.min_ms = math.inf
        self.max_ms = 0.0
        self._buckets: dict[int, int] = {}

    def add(self, latency_ms: float) -> None:
        """Count one finite, nonnegative latency."""
        self.count += 1
        self.mean_ms += (latency_ms - self.mean_ms) / self.count
        self.min_ms = min(self.min_ms, latency_ms)
        self.max_ms = max(self.max_ms, latency_ms)
        bounded = min(max(latency_ms, _SMALLEST_MS), _LARGEST_MS)
        bucket = math.floor(math.log(bounded / _SMALLEST_MS) / _LOG_GROWTH)
        self._buckets[bucket] = self._buckets.get(bucket, 0) + 1

    def percentile(self, percent: float) -> float:
        """Return the latency that ``percent`` of the samples do not exceed; 0 without samples."""
        if not self.count:
            return 0.0
        wanted = percent / 100 * (self.count - 1)
        seen = 0
        for bucket in sorted(self._buckets):
            seen += self._buckets[bucket]
            if seen > wanted:
                middle = _SMALLEST_MS * math.exp((bucket + 0.5) * _LOG_GROWTH)
                return min(max(middle, self.min_ms), self.max_ms)
        return self.max_ms

    def percentiles(self) -> dict[str, float]:
        """Return the percentiles a summary reports."""
        return {f"p{percent}_ms": self.percentile(percent) for percent in _PERCENTILES}


class RunStatistics:
    """Everything ``build_summary`` reports, kept up to date one record at a time."""

    def __init__(self) -> None:
        self.successes = 0
        self.failures = 0
        self.overall = LatencyHistogram()
        self._by_name: dict[str, LatencyHistogram] = {}

    def add(self, record: Mapping[str, Any], successful: bool) -> None:
        """Count one record. Per-name latencies cover successes only, as in ``build_summary``."""
        if successful:
            self.successes += 1
        else:
            self.failures += 1
        latency = finite_number(record.get("response_time_ms"))
        if latency is None or latency < 0:
            return
        self.overall.add(latency)
        if successful:
            name = str(record.get("name") or record.get("test_url") or "unknown")
            self._by_name.setdefault(name, LatencyHistogram()).add(latency)

    def summary(self) -> dict[str, Any]:
        """Return the shape of ``build_summary`` with percentiles read from the histograms."""
        requests = self.successes + self.failures
        return {
            "totals": {
                "requests": requests,
                "successes": self.successes,
                "failures": self.failures,
                "failure_rate": self.failures / max(requests, 1),
            },
            "latency_overall": {
                "count": self.overall.count, "mean_ms": self.overall.mean_ms, **self.overall.percentiles(),
                "max_ms": self.overall.max_ms,
            },
            "per_name": {
                name: {
                    "count": histogram.count, "min_ms": histogram.min_ms, "max_ms": histogram.max_ms,
                    "mean_ms": histogram.mean_ms, **histogram.percentiles(),
                }
                for name, histogram in self._by_name.items()
            },
        }
