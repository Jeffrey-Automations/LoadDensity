"""Run the users that a master assigns, and send it every record."""

import asyncio
import time
from uuid import uuid4

from je_load_density.engine.cluster.outbox import Outbox
from je_load_density.engine.cluster.settings import ClusterSettings
from je_load_density.engine.cluster.wire import HANDSHAKE_SECONDS, Channel, ClusterError, RefusedError, greet_master
from je_load_density.utils.logging.loggin_instance import load_density_logger

_TICK = 0.05
_RETRY_SECONDS = 0.5
DRAIN_SECONDS = 10.0


class Worker:
    """A worker's side of the run.

    It runs users only while it hears from its master. When the connection ends it stops them,
    because the master gives them to other workers, and joins again under the same id.
    """

    mode = "worker"

    def __init__(self, run, settings: ClusterSettings) -> None:
        self._run = run
        self._settings = settings
        self._epoch = uuid4().hex
        self._none = [0] * len(run.workloads)
        self._wanted = self._none
        self._applied = self._none
        self._end: dict | None = None
        self.outbox = Outbox()

    async def drive(self) -> str:
        """Serve the master until it ends the run, and return the state it ended in."""
        await self._run.prepare_users()
        self._run.announce()
        while True:
            channel, welcome = await self._join()
            if channel is None:
                return "cancelled"
            self.outbox.resume(channel, welcome["confirmed"])
            if await self._follow(channel, welcome["lease"]):
                break
            load_density_logger.warning("The connection to the master ended; joining again")
        if self._end is None:
            return "cancelled"
        if self._end.get("state") == "failed":
            raise ClusterError(f"The master ended the run: {self._end.get('reason')}")
        return str(self._end.get("state"))

    async def _join(self) -> tuple[Channel | None, dict]:
        """Connect, trying again for the startup timeout; return no channel when the run was cancelled."""
        deadline = time.monotonic() + self._settings.policy.startup_timeout
        while not self._run.stopping():
            try:
                return await self._connect()
            except RefusedError:
                raise
            except (ClusterError, OSError) as error:  # TimeoutError is an OSError
                if time.monotonic() > deadline:
                    raise ClusterError(
                        f"No master answered at {self._settings.host}:{self._settings.port}: {error}") from error
            await asyncio.sleep(_RETRY_SECONDS)
        return None, {}

    async def _connect(self) -> tuple[Channel, dict]:
        settings = self._settings
        streams = await asyncio.wait_for(asyncio.open_connection(settings.host, settings.port), HANDSHAKE_SECONDS)
        channel = Channel(*streams)
        try:
            greeting = greet_master(channel, settings.token, settings.worker_id, self._epoch,
                                    [workload.user for workload in self._run.workloads])
            return channel, await asyncio.wait_for(greeting, HANDSHAKE_SECONDS)
        except BaseException:
            await channel.close()
            raise

    async def _follow(self, channel: Channel, lease: float) -> bool:
        """Do what the master says; return whether the run is over rather than the connection."""
        self._wanted = self._none
        receiver = asyncio.create_task(self._receive(channel))
        try:
            while self._end is None and not self._run.stopping():
                if receiver.done() or channel.silence > lease:
                    await self._apply(channel, self._none)
                    return False
                await self._apply(channel, self._wanted)
                self.outbox.send(channel)
                await asyncio.wait({receiver}, timeout=_TICK)
            await self._apply(channel, self._none)
            await self._drain(channel, receiver)
            return True
        except Exception as error:
            channel.send("done", missing=self.outbox.unconfirmed, reason=str(error))
            raise
        finally:
            receiver.cancel()
            await asyncio.gather(receiver, return_exceptions=True)
            await channel.close()

    async def _receive(self, channel: Channel) -> None:
        while True:
            message = await channel.receive()
            kind = message["type"]
            if kind == "users":
                self._wanted = message["counts"]
            elif kind == "confirm":
                self.outbox.confirm(message["sequence"])
            elif kind == "ping":
                channel.send("status", users=self._run.active_users)
            elif kind == "stop":
                self._end = message

    async def _apply(self, channel: Channel, counts: list[int]) -> None:
        self._run.check_users()
        if counts == self._applied:
            return
        await self._run.assign(counts)
        self._applied = counts
        channel.send("status", users=self._run.active_users)

    async def _drain(self, channel: Channel, receiver: asyncio.Task) -> None:
        """Give the last records a bounded time to arrive, and tell the master how many did not."""
        deadline = time.monotonic() + DRAIN_SECONDS
        while self.outbox.unconfirmed and not receiver.done() and time.monotonic() < deadline:
            self.outbox.send(channel)
            await asyncio.wait({receiver}, timeout=_TICK)
        missing = self.outbox.unconfirmed + self.outbox.dropped
        channel.send("done", missing=missing, reason=None)
        if missing:
            load_density_logger.warning(f"The master did not confirm {missing} records of this worker")
