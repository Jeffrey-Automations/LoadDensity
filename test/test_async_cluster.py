"""Distributed runs of the asyncio engine: real connections, all parts in one event loop."""

import asyncio
import json
from contextlib import asynccontextmanager
from uuid import uuid4

import pytest

from je_load_density.engine.asyncio_engine import AsyncRunHandle
from je_load_density.engine.cluster import wire
from je_load_density.engine.cluster.assignment import Assignment
from je_load_density.engine.cluster.outbox import Outbox
from je_load_density.engine.entrypoints import start_test
from je_load_density.utils.reliability.failure_budget import CircuitOpenError, FailureBudget
from je_load_density.utils.reliability.run_control import install_guard, remove_guard

_FAST = {"worker_heartbeat_interval": 0.2, "worker_lost_timeout": 0.6, "worker_startup_timeout": 5}
_TOKEN = uuid4().hex
_ENTRY = {"Method": "GET", "test_url": "http://a/", "name": "a", "status_code": "200", "start_time": 1.0,
          "response_time_ms": 2.0, "response_length": 3, "error": None}


@asynccontextmanager
async def _target(answer=b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nok"):
    async def handle(reader, writer):
        try:
            while await reader.readuntil(b"\r\n\r\n"):
                writer.write(answer)
                await writer.drain()
        except (EOFError, OSError):
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(handle, "127.0.0.1", 0)
    try:
        yield f"http://127.0.0.1:{server.sockets[0].getsockname()[1]}"
    finally:
        server.close()


def _tasks(url):
    return [{"request_url": url, "name": "page", "think_time": 0.02}]


async def _master(tasks, users=6, seconds=1.0, **options):
    handle = AsyncRunHandle(tasks, users, seconds, runner_mode="master", master_bind_port=0,
                            **{"spawn_rate": 1000, **_FAST, **options})
    await handle.start()
    while handle.cluster.port is None and not handle._task.done():
        await asyncio.sleep(0.01)
    return handle


async def _worker(master, tasks, name, **options):
    handle = AsyncRunHandle(tasks, 1, 1, runner_mode="worker", worker_id=name, master_port=master.cluster.port,
                            **{**_FAST, **options})
    return await handle.start()


async def _until(condition, seconds=5.0):
    async with asyncio.timeout(seconds):
        while not condition():
            await asyncio.sleep(0.01)


def _total(result):
    return result["summary"]["totals"]["requests"]


def test_users_are_shared_and_every_record_reaches_the_master():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=5, expected_workers=2)
            workers = [await _worker(master, _tasks(url), name) for name in ("one", "two")]
            await _until(lambda: master.snapshot()["users"] == 5)
            shares = sorted(worker.active_users for worker in workers)
            return shares, await master.wait(), [await worker.wait() for worker in workers]

    shares, result, parts = asyncio.run(run())
    assert shares == [2, 3]
    assert _total(result) == sum(map(_total, parts)) > 0
    assert result["state"] == "completed"
    assert all(part["state"] == "completed" for part in parts)
    health = result["distributed_health"]
    assert (health["status"], health["reason"], health["affected_workers"]) == ("stopped", None, [])
    assert health["workers"] == {"one": "stopped", "two": "stopped"}
    assert health["missing_records"] == 0


def test_users_of_a_lost_worker_move_to_the_others():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=4, seconds=1.5, expected_workers=2)
            stays, leaves = [await _worker(master, _tasks(url), name) for name in ("stays", "leaves")]
            await _until(lambda: master.snapshot()["users"] == 4)
            leaves._task.cancel()
            await asyncio.gather(leaves._task, return_exceptions=True)
            await _until(lambda: stays.active_users == 4)
            during = master.snapshot()["distributed_health"]
            return during, await master.wait(), await stays.wait()

    during, result, _part = asyncio.run(run())
    assert (during["status"], during["workers"]["leaves"]) == ("degraded", "lost")
    health = result["distributed_health"]
    assert result["state"] == "completed"
    assert (health["status"], health["affected_workers"]) == ("degraded", ["leaves"])
    assert health["reason"] == "1 of 2 workers were missing at the end"


def test_worker_joins_again_after_its_connection_broke_without_repeating_records():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=4, seconds=2.5, expected_workers=2)
            workers = [await _worker(master, _tasks(url), name) for name in ("one", "two")]
            await _until(lambda: master.snapshot()["users"] == 4)
            member = master.cluster._members["one"]
            broken = member.channel
            broken.abort()
            await _until(lambda: member.channel is not broken)
            await _until(lambda: [worker.active_users for worker in workers] == [2, 2])
            return await master.wait(), [await worker.wait() for worker in workers]

    result, parts = asyncio.run(run())
    assert _total(result) == sum(map(_total, parts))
    health = result["distributed_health"]
    assert (health["status"], health["affected_workers"]) == ("stopped", ["one"])


def test_silent_worker_is_replaced_and_stops_its_own_users_first():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=4, seconds=2.0, expected_workers=2)
            silent, other = [await _worker(master, _tasks(url), name) for name in ("silent", "other")]
            await _until(lambda: master.snapshot()["users"] == 4)
            # Nothing the master sends arrives any more, though the connection stays open.
            member = master.cluster._members["silent"]
            member.channel.send = lambda *_args, **_fields: None
            await _until(lambda: silent.active_users == 0)
            assert other.active_users == 2
            await _until(lambda: other.active_users + silent.active_users == 4)
            master.stop()
            return await master.wait()

    assert asyncio.run(run())["distributed_health"]["affected_workers"] == ["silent"]


def test_run_fails_once_all_workers_are_lost():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=2, seconds=30)
            worker = await _worker(master, _tasks(url), "only")
            await _until(lambda: master.snapshot()["users"] == 2)
            worker.stop()
            with pytest.raises(wire.ClusterError, match="all workers were lost"):
                await master.wait()
            return master.snapshot(), await worker.wait()

    result, part = asyncio.run(run())
    assert result["state"] == "failed"
    assert result["distributed_health"]["status"] == "failed"
    assert part["state"] == "cancelled"
    assert _total(result) == _total(part)


@pytest.mark.parametrize("policy, joined, error", [("fail", 1, TimeoutError), ("degraded", 0, TimeoutError),
                                                   ("degraded", 1, None)])
def test_startup_policy_decides_about_missing_workers(policy, joined, error):
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=2, seconds=0.3, expected_workers=2,
                                   worker_startup_policy=policy, worker_startup_timeout=0.5)
            workers = [await _worker(master, _tasks(url), f"w{index}") for index in range(joined)]
            results = await asyncio.gather(master.wait(), *(worker.wait() for worker in workers),
                                           return_exceptions=True)
            return results, master.snapshot()["distributed_health"]

    (result, *parts), health = asyncio.run(run())
    if error is None:
        assert result["state"] == "completed"
        assert health["status"] == "degraded"
        return
    assert isinstance(result, error)
    assert f"only {joined}/2" in str(result)
    assert health["status"] == "failed"
    assert all("The master ended the run: only" in str(part) for part in parts)


def test_only_workers_with_the_token_and_the_same_users_are_let_in():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=1, seconds=0.3, cluster_token=_TOKEN)
            wrong = await _worker(master, _tasks(url), "wrong", cluster_token=uuid4().hex)
            with pytest.raises(wire.RefusedError, match="the tokens differ"):
                await wrong.wait()
            other = await _worker(master, [{"payload": "x"}], "other", cluster_token=_TOKEN,
                                  user="socket_user", base_url="127.0.0.1:1")
            with pytest.raises(wire.RefusedError, match="other user types"):
                await other.wait()
            assert master.snapshot()["distributed_health"]["workers"] == {}
            good = await _worker(master, _tasks(url), "good", cluster_token=_TOKEN)
            await good.wait()
            return await master.wait()

    assert list(asyncio.run(run())["distributed_health"]["workers"]) == ["good"]


def test_worker_does_not_follow_a_master_without_the_token():
    async def impostor(reader, writer):
        channel = wire.Channel(reader, writer)
        channel.send("challenge", protocol=wire.PROTOCOL, nonce="n")
        await channel.receive()
        channel.send("welcome", protocol=wire.PROTOCOL, proof="0" * 64, confirmed=0, lease=9)

    async def run():
        server = await asyncio.start_server(impostor, "127.0.0.1", 0)
        handle = AsyncRunHandle(_tasks("http://127.0.0.1:1"), 1, 1, runner_mode="worker", cluster_token=_TOKEN,
                                master_port=server.sockets[0].getsockname()[1])
        await handle.start()
        try:
            with pytest.raises(wire.RefusedError, match="the tokens differ"):
                await handle.wait()
        finally:
            server.close()

    asyncio.run(run())


def test_second_worker_of_the_same_name_is_refused():
    async def run():
        async with _target() as url:
            master = await _master(_tasks(url), users=1, seconds=0.5)
            first = await _worker(master, _tasks(url), "same")
            await _until(lambda: master.snapshot()["users"] == 1)
            second = await _worker(master, _tasks(url), "same")
            with pytest.raises(wire.RefusedError, match="another worker is called same"):
                await second.wait()
            await first.wait()
            return await master.wait()

    assert asyncio.run(run())["distributed_health"]["affected_workers"] == []


async def _raw_worker(master, name="raw", epoch="e"):
    channel = wire.Channel(*await asyncio.open_connection("127.0.0.1", master.cluster.port))
    welcome = await wire.greet_master(channel, "", name, epoch, ["http_user"])
    return channel, welcome


def test_batch_that_is_sent_again_counts_once():
    async def run():
        master = await _master(_tasks("http://a/"), users=1, seconds=30)
        channel, welcome = await _raw_worker(master)
        assert welcome["confirmed"] == 0
        for _ in range(2):
            channel.send("records", sequence=1, entries=[_ENTRY, {**_ENTRY, "error": "HTTP 500"}])
        await _until(lambda: master.cluster._members["raw"].sequence == 1)
        channel.abort()
        channel, welcome = await _raw_worker(master)
        assert welcome["confirmed"] == 1
        channel.send("records", sequence=1, entries=[_ENTRY])
        channel.send("records", sequence=2, entries=[_ENTRY])
        await _until(lambda: master.cluster._members["raw"].sequence == 2)
        channel.send("done", missing=0, reason=None)
        master.stop()
        return await master.wait()

    totals = asyncio.run(run())["summary"]["totals"]
    assert (totals["requests"], totals["failures"]) == (3, 1)


@pytest.mark.parametrize("frame, reason", [
    ({"kind": "records", "sequence": 1, "entries": [{"name": "x"}]}, "a record is malformed"),
    ({"kind": "records", "sequence": 2, "entries": []}, "records are missing"),
    ({"kind": "status", "users": -1}, "needs a number in users"),
    ({"kind": "run", "command": "x"}, "unknown frame 'run'"),
])
def test_worker_that_breaks_the_protocol_is_dropped(frame, reason, monkeypatch):
    reasons = []

    async def run():
        master = await _master(_tasks("http://a/"), users=1, seconds=30, expected_workers=2)
        lose = master.cluster._lose
        monkeypatch.setattr(master.cluster, "_lose", lambda *args: (reasons.append(args[2]), lose(*args)))
        channel, _welcome = await _raw_worker(master)
        channel.send(frame["kind"], **{key: value for key, value in frame.items() if key != "kind"})
        await _until(lambda: reasons)
        master.stop()
        await master.wait()

    asyncio.run(run())
    assert reason in reasons[0]


@pytest.mark.parametrize("greeting", [b"GET / HTTP/1.1\r\n\r\n", (4096).to_bytes(4, "big") + b"[" * 4096,
                                      (2).to_bytes(4, "big") + b"{}"])
def test_strangers_are_turned_away(greeting):
    async def run():
        master = await _master(_tasks("http://a/"), users=1, seconds=30)
        reader, writer = await asyncio.open_connection("127.0.0.1", master.cluster.port)
        writer.write(greeting)
        answer = await asyncio.wait_for(reader.read(), 5)
        writer.close()
        master.stop()
        await master.wait()
        return answer

    answer = asyncio.run(run())
    refusal = answer[answer.index(b"refused") - len(b'{"type": "'):]
    assert json.loads(refusal)["type"] == "refused"


def test_guard_on_the_master_judges_the_requests_of_the_workers():
    guard = FailureBudget(threshold=0.5, min_samples=5)

    async def run():
        async with _target(b"HTTP/1.1 500 X\r\nContent-Length: 0\r\n\r\n") as url:
            master = await _master(_tasks(url), users=2, seconds=30)
            worker = await _worker(master, _tasks(url), "one")
            with pytest.raises(CircuitOpenError):
                await master.wait()
            return master.state, await worker.wait()

    install_guard(guard)
    try:
        state, part = asyncio.run(run())
    finally:
        remove_guard(guard)
    assert (state, part["state"]) == ("aborted", "aborted")


def test_load_shape_and_mix_apply_to_all_workers_together():
    async def run():
        async with _target() as url:
            mix = [{"user": "http_user", "weight": 3, "tasks": _tasks(url)},
                   {"user": "http_user", "weight": 1, "tasks": _tasks(url)}]
            shape = {"load_shape": "stages", "shape_config": {"stages": [
                {"duration": 1, "users": 8, "spawn_rate": 100}, {"duration": 1.6, "users": 4, "spawn_rate": 100}]}}
            master = await _master(None, users=1, seconds=30, expected_workers=2, user_mix=mix, **shape)
            workers = [await _worker(master, None, name, user_mix=mix) for name in ("one", "two")]
            await _until(lambda: master.snapshot()["users"] == 8)
            kinds = [worker.cluster._applied for worker in workers]
            await _until(lambda: master.snapshot()["users"] == 4)
            result = await master.wait()
            await asyncio.gather(*(worker.wait() for worker in workers))
            return kinds, result

    kinds, result = asyncio.run(run())
    assert kinds == [[3, 1], [3, 1]]
    assert result["state"] == "completed"


@pytest.mark.parametrize("weights, steps", [([1], [1, 7, 3, 0, 12]), ([3, 1], [4, 40, 41, 8]),
                                            ([5, 2, 1], [8, 80, 79, 16, 3])])
def test_assignment_is_even_and_follows_the_weights(weights, steps):
    assignment = Assignment(weights)
    assignment.set_workers(["a", "b", "c"])
    for users in steps:
        assignment.resize(users)
        loads = [sum(counts) for counts in assignment.counts.values()]
        kinds = [sum(column) for column in zip(*assignment.counts.values(), strict=True)]
        assert sum(loads) == users
        assert max(loads) - min(loads) <= 1
        assert all(abs(kind - users * weight / sum(weights)) <= 1
                   for kind, weight in zip(kinds, weights, strict=True))


def test_assignment_moves_only_what_a_changed_set_of_workers_needs():
    assignment = Assignment([1])
    assignment.set_workers(["a", "b"])
    assignment.resize(10)
    assignment.set_workers(["a", "b", "c"])
    assert assignment.total == 10
    assignment.resize(10)
    assert sorted(counts[0] for counts in assignment.counts.values()) == [3, 3, 4]
    assignment.set_workers(["a", "c"])
    assert assignment.total in {6, 7}
    assignment.set_workers([])
    assignment.resize(5)
    assert assignment.total == 0


def test_outbox_is_bounded_and_sends_unconfirmed_batches_again():
    sent = []

    class Recorder:
        def send(self, kind, **fields):
            sent.append((kind, fields["sequence"], len(fields["entries"])))

    outbox = Outbox(limit=450)
    for _ in range(500):
        outbox.add({})
    assert (outbox.dropped, outbox.unconfirmed) == (50, 450)
    outbox.send(Recorder())
    assert sent == [("records", 1, 200), ("records", 2, 200), ("records", 3, 50)]
    outbox.confirm(1)
    sent.clear()
    outbox.resume(Recorder(), confirmed=2)
    assert sent == [("records", 3, 50)]
    assert outbox.unconfirmed == 50


@pytest.mark.parametrize("options, message", [
    ({"runner_mode": "swarm"}, "runner_mode"),
    ({"runner_mode": "master", "master_bind_host": "192.0.2.1"}, "needs a cluster_token"),
    ({"runner_mode": "master", "master_bind_port": 70000}, "port"),
    ({"runner_mode": "worker", "worker_id": 5}, "worker_id"),
    ({"runner_mode": "worker", "cluster_token": 5}, "cluster_token"),
    ({"runner_mode": "master", "worker_lost_timeout": 1}, "worker_lost_timeout"),
    ({"runner_mode": "master", "load_shape": "arrival_rate", "shape_config": {"rate": 1}}, "runner_mode='local'"),
    ({"expected_workers": 2}, "Unsupported native run options"),
])
def test_settings_that_cannot_work_are_refused(options, message, monkeypatch):
    monkeypatch.delenv("LOAD_DENSITY_CLUSTER_TOKEN", raising=False)
    tasks = _tasks("http://a/")
    with pytest.raises(ValueError, match=message):
        start_test({"user": "http_user"}, 1, 1, 1, engine="asyncio", tasks=tasks, **options)
