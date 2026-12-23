"""Open-model load: journeys begin at a set rate, however long the target takes to answer."""

import asyncio
import math
from collections.abc import AsyncIterator, Mapping
from contextlib import asynccontextmanager
from typing import Any

from je_load_density.engine.async_config import number

SHAPE = "arrival_rate"


class ArrivalPlan:
    """Say how many journeys should have begun by a moment of the run.

    ``{"rate": 50}`` holds 50 journeys per second. ``{"stages": [{"duration": 60, "rate": 200}]}``
    moves evenly from the previous stage's rate (``start_rate``, 0 by default, for the first one)
    to the stage's own rate; a stage with the rate of the one before it holds it.
    """

    def __init__(self, config: Mapping[str, Any]) -> None:
        if not isinstance(config, Mapping) or set(config) not in ({"rate"}, {"stages"}, {"stages", "start_rate"}):
            raise ValueError("arrival_rate needs either rate, or stages with an optional start_rate")
        self._stages: list[tuple[float, float, float]] = []
        if "rate" in config:
            self._stages.append((math.inf, *[number(config["rate"], "shape.rate", minimum=0.000001)] * 2))
            return
        if not isinstance(config["stages"], list) or not config["stages"]:
            raise ValueError("arrival_rate stages must be a non-empty list")
        before = number(config.get("start_rate", 0), "shape.start_rate")
        for stage in config["stages"]:
            if not isinstance(stage, dict) or set(stage) != {"duration", "rate"}:
                raise ValueError("arrival_rate stages need duration and rate")
            rate = number(stage["rate"], "shape.rate")
            self._stages.append((number(stage["duration"], "shape.duration", minimum=0.000001), before, rate))
            before = rate

    @property
    def duration(self) -> float:
        """Seconds until the last stage ends; infinite for a constant rate."""
        return sum(stage[0] for stage in self._stages)

    def planned(self, elapsed: float) -> int:
        """Count the journeys that should have begun after ``elapsed`` seconds."""
        total = 0.0
        for duration, first, last in self._stages:
            spent = min(elapsed, duration)
            slope = 0.0 if math.isinf(duration) else (last - first) / duration
            total += first * spent + slope * spent * spent / 2
            elapsed -= spent
            if elapsed <= 0:
                break
        return math.ceil(total)


class Arrivals:
    """Hand journeys to idle users and count the ones that no user was free to run."""

    def __init__(self, plan: ArrivalPlan) -> None:
        self.plan = plan
        self.started = 0
        self.finished = 0
        self.dropped = 0
        self._waiting = asyncio.Semaphore(0)

    @property
    def unfinished(self) -> int:
        """Journeys that are running, or were still running when the test ended."""
        return self.started - self.finished

    def due(self, elapsed: float) -> int:
        """Return how many journeys have to begin now."""
        return max(self.plan.planned(elapsed) - self.started - self.dropped, 0)

    def begin(self) -> None:
        """Let one idle user run a journey."""
        self.started += 1
        self._waiting.release()

    @asynccontextmanager
    async def turn(self) -> AsyncIterator[None]:
        """Wait until a journey is due, and count it once it ran to its end."""
        await self._waiting.acquire()
        yield
        self.finished += 1

    def report(self) -> dict[str, int]:
        """Return the counts for the run's summary."""
        return {"started": self.started, "dropped": self.dropped, "unfinished": self.unfinished}
