"""Give the users of a run to workers, collect their records and replace workers that are lost."""

import asyncio
import time
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from je_load_density.engine.async_config import Ramp
from je_load_density.engine.async_http import store_attempt
from je_load_density.engine.attempt import Attempt
from je_load_density.engine.cluster.assignment import Assignment
from je_load_density.engine.cluster.settings import ClusterSettings
from je_load_density.engine.cluster.wire import HANDSHAKE_SECONDS, PROTOCOL, Channel, ClusterError, greet_worker
from je_load_density.engine.cluster.worker import DRAIN_SECONDS
from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.reliability.run_control import RequestSample, observe_samples
from je_load_density.utils.reliability.worker_policy import WorkerState

_TICK = 0.05
_ENTRY_TEXTS = ("Method", "test_url", "name", "status_code")
_ENTRY_NUMBERS = ("start_time", "response_time_ms", "response_length")


class WorkerRequestError(RuntimeError):
    """A request failed on a worker; only its message reaches the master."""


@dataclass
class _Member:
    """What the master knows about one worker."""

    epoch: str
    channel: Channel
    state: WorkerState = WorkerState.READY
    users: int = 0
    sequence: int = 0
    sent: list[int] | None = None
    affected: bool = False

    @property
    def healthy(self) -> bool:
        return self.state in (WorkerState.READY, WorkerState.RUNNING)


def _count(message: Mapping[str, Any], key: str) -> int:
    value = message.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ClusterError(f"a {message['type']} frame needs a number in {key}")
    return value


def _check_entry(entry: Any) -> None:
    if (not isinstance(entry, dict) or not all(isinstance(entry.get(key), str) for key in _ENTRY_TEXTS)
            or any(isinstance(entry.get(key), bool) or not isinstance(entry.get(key), (int, float))
                   for key in _ENTRY_NUMBERS)
            or not isinstance(entry.get("error"), (str, type(None)))):
        raise ClusterError("a record is malformed")


class Master:
    """The master's side of the run: the clock, the load shape, the results and the workers' health."""

    mode = "master"
    outbox = None

    def __init__(self, run, settings: ClusterSettings) -> None:
        self._run = run
        self._settings = settings
        self._policy = settings.policy
        self._assignment = Assignment([workload.weight for workload in run.workloads])
        self._members: dict[str, _Member] = {}
        self._connections: set[asyncio.Task] = set()
        self._running = False
        self._closing = False
        self._missing = 0
        self._required = self._policy.expected_workers
        self._shortage = 0
        self._failure: str | None = None
        self._pinged = 0.0
        self.port: int | None = None

    @property
    def users(self) -> int:
        """Users that the workers reported as running."""
        return sum(member.users for member in self._healthy.values())

    @property
    def _healthy(self) -> dict[str, _Member]:
        # The dashboard reads this from its own thread while workers come and go.
        return {name: member for name, member in tuple(self._members.items()) if member.healthy}

    async def drive(self) -> str:
        """Run the test on the workers and return the state it ended in."""
        host = None if self._settings.host == "*" else self._settings.host
        server = await asyncio.start_server(self._serve, host, self._settings.port)
        self.port = server.sockets[0].getsockname()[1]
        state, reason = "failed", "the master failed"
        try:
            self._run.announce()
            await self._wait_for_workers()
            if not self._run.stopping():
                self._run.mark_started()
                self._running = True
                self._required = max(self._required, len(self._healthy))
                await self._schedule()
            state, reason = self._run.end_state(), None
            return state
        except Exception as error:
            reason = self._failure = str(error)
            raise
        finally:
            await self._finish(state, reason)
            server.close()

    async def _wait_for_workers(self) -> None:
        needed = max(1, self._policy.expected_workers)
        deadline = time.monotonic() + self._policy.startup_timeout
        while len(self._healthy) < needed and not self._run.stopping():
            if time.monotonic() > deadline:
                message = (f"only {len(self._healthy)}/{needed} healthy ready workers joined within "
                           f"{self._policy.startup_timeout}s")
                if self._policy.startup_policy == "degraded" and self._healthy:
                    load_density_logger.warning(message)
                    return
                raise TimeoutError(message)
            self._watch()
            await asyncio.sleep(_TICK)

    async def _schedule(self) -> None:
        run = self._run
        ramp = Ramp(run.shape, run.shape_config, run.users, run.spawn_rate)
        while True:
            self._watch()
            elapsed = time.monotonic() - run.started
            step = None if run.should_end(elapsed) else ramp.at(elapsed)
            if step is None:
                return
            healthy = self._healthy
            if not healthy:
                raise ClusterError("all workers were lost")
            run.target_users, available = step
            self._assignment.set_workers(healthy)
            # The users of a lost worker start again at the spawn rate, like any others.
            running = self._assignment.total
            allowed = min(run.target_users, running + available)
            self._assignment.resize(allowed)
            ramp.spend(max(0, allowed - running))
            self._tell(healthy)
            await asyncio.sleep(_TICK)

    def _tell(self, members: Mapping[str, _Member]) -> None:
        for name, member in members.items():
            counts = self._assignment.counts[name]
            if counts != member.sent:
                member.channel.send("users", counts=counts)
                member.sent = list(counts)
                member.state = WorkerState.RUNNING

    def _watch(self) -> None:
        """Ask the workers for a sign of life, and give up on those that sent none for too long."""
        now = time.monotonic()
        ping = now - self._pinged >= min(self._policy.heartbeat_interval, self._policy.lost_timeout / 3)
        if ping:
            self._pinged = now
        for name, member in self._healthy.items():
            if member.channel.silence > self._policy.lost_timeout:
                self._lose(name, member, "it stopped answering")
            elif ping:
                member.channel.send("ping")

    def _lose(self, name: str, member: _Member, reason: str) -> None:
        member.state = WorkerState.LOST
        member.affected = member.affected or self._running
        member.users = 0
        member.channel.abort()
        load_density_logger.warning(f"Worker {name} was lost: {reason}")

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        task = asyncio.current_task()
        self._connections.add(task)
        channel = Channel(reader, writer)
        name = None
        try:
            name = await asyncio.wait_for(self._admit(channel), HANDSHAKE_SECONDS)
            await self._listen(name, channel)
        except (ClusterError, TimeoutError) as error:
            if name is None:
                load_density_logger.warning(f"Refused a worker: {error}")
                channel.send("refused", reason=str(error))
            elif self._members[name].channel is channel and self._members[name].healthy:
                self._lose(name, self._members[name], str(error))
        finally:
            self._connections.discard(task)
            await channel.close()

    async def _admit(self, channel: Channel) -> str:
        """Let an authenticated worker in; one that lost its connection continues where it stopped."""
        hello, proof = await greet_worker(channel, self._settings.token)
        name, epoch = hello["worker_id"], hello["epoch"]
        if self._closing:
            raise ClusterError("the run is over")
        if hello.get("kinds") != [workload.user for workload in self._run.workloads]:
            raise ClusterError("its script has other user types than the master's")
        known = self._members.get(name)
        if known is None or known.epoch != epoch:
            if known is not None and known.healthy:
                raise ClusterError(f"another worker is called {name}")
            self._members[name] = _Member(epoch, channel, affected=known is not None and known.affected)
        else:
            if known.healthy:
                self._lose(name, known, "it connected again")
            known.channel, known.state, known.sent = channel, WorkerState.READY, None
        # The worker gives up its users before the master would give them to another one.
        channel.send("welcome", protocol=PROTOCOL, proof=proof, confirmed=self._members[name].sequence,
                     lease=self._policy.lost_timeout * 2 / 3)
        load_density_logger.info(f"Worker {name} joined")
        return name

    async def _listen(self, name: str, channel: Channel) -> None:
        member = self._members[name]
        while member.channel is channel:
            message = await channel.receive()
            kind = message["type"]
            if kind == "records":
                self._take_records(member, message)
                channel.send("confirm", sequence=member.sequence)
            elif kind == "status":
                member.users = _count(message, "users")
            elif kind == "done":
                self._missing += _count(message, "missing")
                if not self._closing:
                    self._lose(name, member, message.get("reason") or "it was stopped")
                member.state, member.users = WorkerState.STOPPED, 0
                return
            else:
                raise ClusterError(f"unknown frame {kind!r}")

    def _take_records(self, member: _Member, message: Mapping[str, Any]) -> None:
        """Store a batch once, also when a worker sends it again on a new connection."""
        sequence, entries = _count(message, "sequence"), message.get("entries")
        if sequence <= member.sequence:
            return
        if sequence != member.sequence + 1 or not isinstance(entries, list):
            raise ClusterError("records are missing")
        for entry in entries:
            _check_entry(entry)
        member.sequence = sequence
        for entry in entries:
            error = None if entry["error"] is None else WorkerRequestError(entry["error"])
            try:
                store_attempt(Attempt(entry, error), self._run)
            except ValueError as invalid:
                raise ClusterError("a record is malformed") from invalid
        observe_samples([RequestSample(entry["name"], float(entry["response_time_ms"]), entry["error"] is not None)
                         for entry in entries])

    async def _finish(self, state: str, reason: str | None) -> None:
        """Stop the workers, wait a bounded time for their last records and close every connection."""
        self._closing = True
        self._shortage = self._required - len(self._healthy)
        for member in self._healthy.values():
            member.channel.send("stop", state=state, reason=reason)
        deadline = time.monotonic() + DRAIN_SECONDS + 1
        while self._healthy and time.monotonic() < deadline:
            self._watch()
            await asyncio.sleep(_TICK)
        for name, member in self._healthy.items():
            self._lose(name, member, "it did not finish")
            self._shortage += 1
        for task in self._connections:
            task.cancel()
        await asyncio.gather(*self._connections, return_exceptions=True)

    def _status(self) -> tuple[str, str | None]:
        if self._failure is not None:
            return "failed", self._failure
        if self._closing and self._missing:
            return "degraded", f"{self._missing} records of the workers did not arrive"
        if self._closing and self._shortage > 0:
            return "degraded", f"{self._shortage} of {self._required} workers were missing at the end"
        if self._closing:
            return "stopped", None
        healthy = len(self._healthy)
        if not self._running:
            return ("ready" if healthy else "connecting"), None
        if healthy < self._required:
            return "degraded", "fewer workers than expected are available"
        return "running", None

    def health(self) -> dict[str, Any]:
        """Describe the workers in the form of a Locust master's ``distributed_health``."""
        status, reason = self._status()
        members = tuple(self._members.items())
        return {"status": status, "reason": reason,
                "workers": {name: member.state.value for name, member in members},
                "target_users": self._run.target_users, "reported_users": self.users,
                "affected_workers": sorted(name for name, member in members if member.affected),
                "missing_records": self._missing,
                "session_continuity": "not guaranteed", "request_replay": False}
