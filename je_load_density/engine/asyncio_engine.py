"""Native asyncio runs with owned connections, tasks, records and cancellation."""

import asyncio
import time
from collections import Counter
from contextlib import AsyncExitStack, nullcontext
from typing import Any, Dict, List, Optional, Union

from je_load_density.engine import arrivals
from je_load_density.engine.async_config import Ramp, number, validate_shape
from je_load_density.engine.async_http import AsyncThrottle, execute_step
from je_load_density.engine.cluster.master import Master
from je_load_density.engine.cluster.settings import ClusterSettings, take_settings
from je_load_density.engine.cluster.worker import Worker
from je_load_density.engine.event_pump import EventPump
from je_load_density.engine.thread_pool import usable_thread_pool
from je_load_density.engine.user_types import ASYNC_USERS, Workload, build_workload
from je_load_density.utils.generate_report.generate_summary_report import build_summary
from je_load_density.utils.parameterization import (
    get_resolver,
    register_csv_sources,
    register_db_sources,
    register_variables,
    use_resolver,
)
from je_load_density.utils.reliability.run_control import RunControl, controlled_run
from je_load_density.utils.scenario.fsm import FsmRunner, StepResult
from je_load_density.utils.scenario.user_mix_rules import check_user_mix
from je_load_density.utils.test_record.run_state import RunState, name_targets, tracked_run
from je_load_density.wrapper.user_template.scenario_runner import _condition_passes, _pick_weighted

_OPTIONS = frozenset(
    {
        "spawn_rate",
        "load_shape",
        "shape_config",
        "user",
        "base_url",
        "connection",
        "user_mix",
        "stop_requested",
        "on_environment",
        "variables",
        "csv_sources",
        "db_sources",
    }
)


def _workloads(tasks: Any, options: dict, http2: bool) -> List[Workload]:
    """Take the settings of the users out of the run's options and check them."""
    shared = {key: options.pop(key) for key in ("base_url", "connection") if key in options}
    user, mix = options.pop("user", None), options.pop("user_mix", None)
    if mix is None:
        return [build_workload({"user": user, "tasks": tasks, **shared}, http2)]
    if user is not None:
        raise ValueError("Give either user or user_mix")
    check_user_mix(mix, ASYNC_USERS)
    return [build_workload({"tasks": tasks, **shared, **entry}, http2) for entry in mix]


def _cluster_role(run: "AsyncRunHandle", settings: Optional[ClusterSettings]) -> Union[Master, Worker, None]:
    if settings is None:
        return None
    return Master(run, settings) if settings.mode == "master" else Worker(run, settings)


class AsyncRunHandle:
    """One run's awaitable lifecycle; stop cooperatively cancels owned I/O."""

    def __init__(self, tasks, users=10, duration_seconds=10.0, **options) -> None:
        self.users = int(number(users, "users", integer=True, minimum=1))
        self.duration = number(duration_seconds, "duration_seconds", minimum=0.000001)
        self.http2 = options.pop("http2", False)
        if not isinstance(self.http2, bool):
            raise ValueError("http2 must be boolean")
        self.workloads = _workloads(tasks, options, self.http2)
        cluster = take_settings(options)
        self.run_context = options.pop("run_context", None)
        limit = options.pop("max_in_flight", None)
        self._configure(options, distributed=cluster is not None)
        self.limit = (
            self._peak_users() if limit is None else int(number(limit, "max_in_flight", integer=True, minimum=1))
        )
        self.successes, self.failures = [], []
        self.workers = []
        self._workload_of: dict[asyncio.Task, Workload] = {}
        self._retiring = set()
        self.state = "created"
        self.started = None
        self.finished = None
        self._task = None
        self._loop = None
        self._stop = asyncio.Event()
        self._throttles = {}
        self.resolver = get_resolver().fork()
        self.events = EventPump()
        self.cluster = _cluster_role(self, cluster)
        self.outbox = None if self.cluster is None else self.cluster.outbox

    def _configure(self, options: dict, distributed: bool) -> None:
        unknown = set(options) - _OPTIONS
        if unknown:
            raise ValueError(f"Unsupported native run options: {sorted(unknown)}")
        self.options = options
        self.spawn_rate = number(options.get("spawn_rate", self.users), "spawn_rate", minimum=0.000001)
        self.shape = options.get("load_shape")
        self.shape_config = options.get("shape_config") or {}
        self.arrivals = None
        if self.shape == arrivals.SHAPE:
            if len(self.workloads) > 1:
                raise ValueError(f"{arrivals.SHAPE} needs one kind of user")
            if distributed:
                raise ValueError(f"{arrivals.SHAPE} needs runner_mode='local'")
            self.arrivals = arrivals.Arrivals(arrivals.ArrivalPlan(self.shape_config))
        else:
            validate_shape(self.shape, self.shape_config)
        self.base_url = ", ".join(dict.fromkeys(filter(None, (load.users.host for load in self.workloads))))
        self.target_users = 0
        for name in ("stop_requested", "on_environment"):
            if options.get(name) is not None and not callable(options[name]):
                raise ValueError(f"{name} must be callable")

    def _peak_users(self) -> int:
        if self.arrivals is not None:
            return self.users
        if self.shape == "stages":
            return max(self.users, *(int(stage.get("users", 0)) for stage in self.shape_config["stages"]))
        return max(
            self.users,
            int(self.shape_config.get("users", 0)),
            int(self.shape_config.get("baseline_users", 0)),
            int(self.shape_config.get("spike_users", 0)),
        )

    async def start(self):
        if self._task is not None:
            raise RuntimeError("A run handle can only be started once")
        self._loop = asyncio.get_running_loop()
        self.semaphore = asyncio.Semaphore(self.limit)
        self._task = asyncio.create_task(self._execute())
        # Let the owned run begin before returning control to the caller.
        try:
            await asyncio.sleep(0)
        except asyncio.CancelledError:
            self._task.cancel()
            await asyncio.gather(self._task, return_exceptions=True)
            raise
        return self

    def stop(self) -> None:
        if self._loop is None:
            self._stop.set()
        else:
            self._loop.call_soon_threadsafe(self._stop.set)

    async def wait(self) -> dict:
        if self._task is None:
            raise RuntimeError("Start the run before waiting")
        return await self._task

    def snapshot(self) -> dict:
        elapsed = 0 if self.started is None else (self.finished or time.monotonic()) - self.started
        total = len(self.successes) + len(self.failures)
        summary = build_summary(self.successes, self.failures)
        if self.arrivals is not None:
            summary["arrivals"] = self.arrivals.report()
        master = self.cluster if isinstance(self.cluster, Master) else None
        return {
            "engine": "asyncio",
            "state": self.state,
            "users": self.active_users if master is None else master.users,
            "target": self.base_url,
            "elapsed_seconds": elapsed,
            "rps": total / max(elapsed, 0.000001),
            "requests": len(self.successes),
            "failures": len(self.failures),
            "summary": summary,
            **({} if master is None else {"distributed_health": master.health()}),
        }

    def describe(self) -> RunState:
        """Return what the dashboard shows of this run; cheap, and safe to call from another thread."""
        master = self.cluster if isinstance(self.cluster, Master) else None
        health = {} if master is None else master.health()
        elapsed = 0.0 if self.started is None else (self.finished or time.monotonic()) - self.started
        return {
            "engine": "asyncio",
            "mode": "local" if self.cluster is None else self.cluster.mode,
            "state": "starting" if self.state == "created" else self.state,
            "target": name_targets([(load.users.host, load.users.payload["tasks"]) for load in self.workloads],
                                   self.resolver.resolve_static),
            "users": self.active_users if master is None else master.users,
            "target_users": self.target_users,
            "elapsed_seconds": elapsed,
            "planned_seconds": self.duration,
            "workers": health.get("workers", {}),
            "health": health.get("status"),
            "reason": health.get("reason"),
        }

    @property
    def active_users(self) -> int:
        """Virtual users that run in this process."""
        return sum(not task.done() for task in self.workers)

    def throttle(self, config: dict) -> AsyncThrottle:
        key = str(config.get("key", "default"))
        settings = (float(config["rps"]), int(config.get("burst", 1)))
        if key not in self._throttles:
            self._throttles[key] = (settings, AsyncThrottle(*settings))
        previous, throttle = self._throttles[key]
        if settings != previous:
            raise ValueError(f"Throttle {key!r} has conflicting settings")
        return throttle

    def _prepare_sources(self) -> None:
        register_variables(self.options.get("variables") or {})
        register_csv_sources(self.options.get("csv_sources") or [])
        register_db_sources(self.options.get("db_sources") or [])

    async def _execute(self) -> dict:
        # Only the master judges a distributed run, because a worker sees a part of the requests.
        control = nullcontext(RunControl()) if isinstance(self.cluster, Worker) else controlled_run()
        with control as self._control, usable_thread_pool(self._loop), tracked_run(self.describe):
            try:
                await self._run()
            finally:
                await self.events.close()
        if self._control.aborted:
            self.state = "aborted"
        self._control.raise_if_aborted()
        return self.snapshot()

    async def _run(self) -> None:
        primary_failure = False
        resources = AsyncExitStack()
        scope = nullcontext()
        if self.run_context is not None:
            from je_load_density.utils.test_record.run_context import use_run_context

            scope = use_run_context(self.run_context)
        try:
            with scope, use_resolver(self.resolver):
                self._prepare_sources()
                self._resources = resources
                self.state = await (self._drive_local() if self.cluster is None else self.cluster.drive())
        except asyncio.CancelledError:
            primary_failure = True
            self.state = "cancelled"
            raise
        except Exception:
            primary_failure = True
            self.state = "failed"
            raise
        finally:
            results = await self._cancel_workers()
            try:
                if not primary_failure:
                    self._raise_worker_errors(results)
            finally:
                await resources.aclose()
                self.finished = time.monotonic()

    async def _drive_local(self) -> str:
        await self.prepare_users()
        self.mark_started()
        self.announce()
        await (self._schedule() if self.arrivals is None else self._schedule_arrivals())
        return self.end_state()

    async def prepare_users(self) -> None:
        """Report mistakes that no request could survive before the clock starts."""
        for workload in self.workloads:
            await workload.users.prepare(self._resources)

    def announce(self) -> None:
        """Hand this run to the ``on_environment`` callback."""
        callback = self.options.get("on_environment")
        if callback is not None:
            callback(self)

    def mark_started(self) -> None:
        """Start the clock of the run."""
        self.started = time.monotonic()
        self.state = "running"

    def end_state(self) -> str:
        """Tell how the load ended: ``aborted`` by a guard, ``cancelled`` or ``completed``."""
        if self._control.aborted:
            return "aborted"
        return "cancelled" if self._stop.is_set() else "completed"

    def _stop_workers(self, workers: list) -> None:
        self._retiring.update(workers)
        for task in workers:
            if not task.done():
                task.cancel()

    def worker_stop_requested(self) -> bool:
        """Keep stop intent even when transport cancellation scopes absorb the exception."""
        return self._stop.is_set() or asyncio.current_task() in self._retiring

    async def _cancel_workers(self) -> list:
        self._stop.set()
        self._stop_workers(self.workers)
        try:
            return await asyncio.gather(*self.workers, return_exceptions=True)
        finally:
            self._retiring.clear()

    def _raise_worker_errors(self, results: list) -> None:
        for result in results:
            if isinstance(result, Exception):
                self.state = "failed"
                raise result

    def check_users(self) -> None:
        """Raise the error of a user that broke, and forget the ones that ended."""
        for task in self.workers:
            if task.done() and not task.cancelled():
                task.result()
        self.workers = [task for task in self.workers if not task.done()]

    async def _schedule(self) -> None:
        ramp = Ramp(self.shape, self.shape_config, self.users, self.spawn_rate)
        while True:
            self.check_users()
            elapsed = time.monotonic() - self.started
            step = None if self.should_end(elapsed) else ramp.at(elapsed)
            if step is None:
                return
            self.target_users = step[0]
            await self._resize(*step)
            ramp.spend(self._spawned)
            await asyncio.sleep(min(0.02, max(0, self.duration - elapsed)))

    def should_end(self, elapsed: float) -> bool:
        """Tell whether the time is over, a guard stopped the run or the caller did."""
        return elapsed >= self.duration or self._control.aborted or self.stopping()

    def stopping(self) -> bool:
        """Tell whether the caller stopped the run, by :meth:`stop` or its ``stop_requested`` callback."""
        callback = self.options.get("stop_requested")
        if callback is not None and callback():
            self._stop.set()
        return self._stop.is_set()

    async def _schedule_arrivals(self) -> None:
        """Begin each journey when it is due; when all ``users`` are busy, count it as dropped."""
        queue = self.arrivals
        end = queue.plan.duration
        self.target_users = self.users
        while True:
            self.check_users()
            elapsed = time.monotonic() - self.started
            if elapsed >= end or self.should_end(elapsed):
                return
            for _ in range(queue.due(elapsed)):
                if queue.unfinished == len(self.workers):
                    if len(self.workers) >= self.users:
                        queue.dropped += 1
                        continue
                    self._spawn()
                queue.begin()
            await asyncio.sleep(0.005)

    def _next_workload(self) -> Workload:
        """Choose the kind of user that is furthest below its share of the running ones."""
        running = Counter(map(id, self._workload_of.values()))
        return min(self.workloads, key=lambda workload: (running[id(workload)] + 1) / workload.weight)

    def _spawn(self, workload: Workload | None = None) -> None:
        workload = workload or self._next_workload()
        task = asyncio.create_task(self._user(workload, self.resolver.fork()))
        self._workload_of[task] = workload
        task.add_done_callback(self._workload_of.pop)
        self.workers.append(task)

    async def _resize(self, count: int, available: int) -> None:
        await self._retire(self.workers[count:])
        self._spawned = min(max(count - len(self.workers), 0), available)
        for _ in range(self._spawned):
            self._spawn()

    async def _retire(self, excess: list) -> None:
        if excess:
            self._stop_workers(excess)
            results = await asyncio.gather(*excess, return_exceptions=True)
            self._retiring.difference_update(excess)
            self._raise_worker_errors(results)
            self.workers = [task for task in self.workers if task not in excess]

    async def assign(self, counts: List[int]) -> None:
        """Run ``counts[i]`` users of the i-th kind, as the master of a distributed run asks."""
        if self.started is None and any(counts):
            self.mark_started()
        self.target_users = sum(counts)
        excess = []
        for workload, count in zip(self.workloads, counts, strict=True):
            running = [task for task in self.workers if self._workload_of.get(task) is workload]
            excess += running[count:]
            for _ in range(count - len(running)):
                self._spawn(workload)
        await self._retire(excess)

    async def _user(self, workload: Workload, resolver) -> None:
        payload = workload.users.payload
        with use_resolver(resolver):
            async with workload.users.session() as session:
                while not self.worker_stop_requested():
                    if self.arrivals is None:
                        await self._journey(session, payload)
                        await asyncio.sleep(0.001)
                    else:
                        await self.arrivals.turn()
                        await self._journey(session, payload)
                        self.arrivals.finished += 1

    async def _journey(self, session, payload: dict) -> None:
        tasks = payload["tasks"]
        if payload["mode"] == "fsm":
            walk = FsmRunner(tasks).begin(payload["max_steps"])
            while walk.task is not None and not self.worker_stop_requested():
                walk.advance((await self._step(session, walk.task)).value)
            return
        if payload["mode"] == "weighted":
            chosen = _pick_weighted(tasks)
            tasks = [] if chosen is None else [chosen]
        for task in tasks:
            if self.worker_stop_requested():
                return
            await self._step(session, task)

    async def _step(self, session, task: dict) -> StepResult:
        if not _condition_passes(task):
            return StepResult.SKIPPED
        return StepResult.SUCCESS if await execute_step(session, task, self) else StepResult.FAILURE


async def run_async_load(
    tasks: List[Dict[str, Any]],
    users: int = 10,
    duration_seconds: float = 10.0,
    http2: bool = False,
    max_in_flight: Optional[int] = None,
    run_context=None,
    **options,
) -> Dict[str, Any]:
    """Await a load run; legacy requests counts successes, summary counts attempts.

    ``user`` selects a type of ``engine.user_types.ASYNC_USERS``, HTTP by default, and ``base_url``
    and ``connection`` its default target. ``user_mix`` lists several kinds of users instead.
    ``runner_mode`` ``master`` or ``worker`` spreads the users over several processes, see
    ``engine.cluster.settings`` for its options.
    """
    handle = AsyncRunHandle(
        tasks, users, duration_seconds, http2=http2, max_in_flight=max_in_flight, run_context=run_context, **options
    )
    await handle.start()
    return await handle.wait()
