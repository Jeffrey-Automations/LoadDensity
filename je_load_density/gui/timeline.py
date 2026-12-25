"""One run on one time axis: the users that ran and how the target answered, without Qt."""

import math
from collections.abc import Mapping
from typing import Any, NamedTuple

MAX_SECONDS = 3600
_COLUMNS = ("second", "users", "requests_per_second", "failed_per_second", "p50_ms", "p95_ms", "p99_ms")


class Row(NamedTuple):
    """One second of the run; a latency is ``None`` when no request started in it."""

    second: float
    users: int | None
    rps: float
    failed_rps: float
    p50_ms: float | None
    p95_ms: float | None
    p99_ms: float | None


class Timeline:
    """Collect what the snapshots carry, up to the newest hour, and keep it after the run."""

    def __init__(self) -> None:
        self._origin: float | None = None
        self._windows: dict[float, Mapping[str, Any]] = {}
        self._users: dict[int, tuple[float, int]] = {}
        self._newest_users: tuple[float, int] | None = None
        self.planned_seconds: float | None = None

    def add(self, snapshot: Mapping[str, Any]) -> None:
        """Merge one snapshot; a second that was still open is replaced by its newer values.

        Nothing is shown before the engine reports a run, because only the run says when second zero was.
        """
        run, now = snapshot.get("run"), snapshot.get("time")
        if not run or now is None:
            return
        if self._origin is None:
            self._origin = now - run["elapsed_seconds"]
        self.planned_seconds = run["planned_seconds"]
        self._newest_users = (max(0.0, now - self._origin), run["users"])
        self._users.setdefault(math.floor(self._newest_users[0]), self._newest_users)
        for window in snapshot.get("windows") or []:
            self._windows[window["start_time"]] = window
        for held in (self._windows, self._users):
            for key in sorted(held)[:-MAX_SECONDS]:
                del held[key]

    def rows(self) -> list[Row]:
        """Return the seconds in order. The second in progress is left out: its rate is not known yet."""
        rows = []
        for start in sorted(self._windows):
            window = self._windows[start]
            length = window["duration_seconds"]
            second = start + length / 2 - self._origin
            if length < 0.5 or second < 0:
                continue
            _seen, users = self._users.get(math.floor(second), (second, None))
            rows.append(Row(second, users, window["rps"], window.get("failed_rps", 0.0),
                            window["p50_ms"], window["p95_ms"], window["p99_ms"]))
        return rows

    def users(self) -> list[tuple[float, float]]:
        """Return the running users, once per second and as they are now."""
        points = [(second, float(count)) for _key, (second, count) in sorted(self._users.items())]
        if self._newest_users and self._newest_users[0] > points[-1][0]:
            points.append((self._newest_users[0], float(self._newest_users[1])))
        return points

    @property
    def elapsed(self) -> float:
        """Seconds the run has taken so far."""
        return self._newest_users[0] if self._newest_users else 0.0

    def csv(self) -> str:
        """Write the values behind the charts as comma separated text."""
        lines = [",".join(_COLUMNS)]
        lines += [",".join("" if value is None else str(value) if isinstance(value, int) else f"{value:.3f}"
                           for value in row) for row in self.rows()]
        return "\n".join(lines) + "\n"
