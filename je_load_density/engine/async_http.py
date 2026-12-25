"""User-owned native HTTP clients, measured attempts and asynchronous pacing."""

import asyncio
import time
from contextlib import AsyncExitStack

from je_load_density.engine.attempt import Attempt
from je_load_density.utils.parameterization import parameter_resolver
from je_load_density.utils.reliability.adaptive_retry import AdaptiveRetryPolicy, classify_error
from je_load_density.utils.reliability.network_conditioner import current_conditioner
from je_load_density.utils.test_record.contract import record_request
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.wrapper.user_template._common import absolute_url
from je_load_density.wrapper.user_template.request_executor import _build_kwargs, judge_response
from je_load_density.wrapper.user_template.scenario_runner import _think_time_seconds


class AsyncThrottle:
    """Run-local token bucket; waiting never blocks the asyncio scheduler."""

    def __init__(self, rps: float, burst: int) -> None:
        self.rps = rps
        self.burst = burst
        self.tokens = float(burst)
        self.updated = time.monotonic()
        self.lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Wait for a token and take it; users are served one after the other."""
        async with self.lock:
            now = time.monotonic()
            self.tokens = min(self.burst, self.tokens + (now - self.updated) * self.rps) - 1
            self.updated = now
            if self.tokens >= 0:
                return
            try:
                await asyncio.sleep(-self.tokens / self.rps)
            except asyncio.CancelledError:
                # A user that is stopped while it waits sends nothing, so its token goes to the next one.
                self.tokens += 1
                raise


class UserClientPool:
    """Reusable transport configurations belong to one virtual user's cookie jar."""

    def __init__(self, httpx, http2: bool, verify_context=None, base_url: str = "") -> None:
        self.httpx = httpx
        self.base_url = base_url
        self.http2 = http2
        self.verify_context = verify_context
        self.clients = {}
        self.cookies = httpx.Cookies()
        self.stack = AsyncExitStack()

    async def __aenter__(self):
        await self.stack.__aenter__()
        return self

    async def __aexit__(self, *args):
        return await self.stack.__aexit__(*args)

    def expand(self, task: dict) -> tuple[dict, ...]:
        """Return the requests that one resolved task stands for: the task itself."""
        return (task,)

    def entry(self, task: dict) -> dict:
        """Return the record of a request before it is sent."""
        url = absolute_url(self.base_url, task.get("request_url") or task.get("url"))
        return {
            "Method": str(task.get("method", "get")).upper(),
            "test_url": url,
            "name": task.get("name") or url,
            "start_time": time.time(),
            "status_code": "0",
            "response_length": 0,
            **{field: task[field] for field in ("step_id", "scenario_id") if task.get(field) is not None},
        }

    async def measure(self, task: dict) -> Attempt:
        """Perform one resolved task and record how long it took and how it ended."""
        return await measure(self, task)

    async def client(self, task: dict):
        options = {"verify": task.get("verify", True), "http2": self.http2}
        cert = task.get("cert", task.get("client_cert"))
        if options["verify"] is True and self.verify_context is not None and cert is None:
            options["verify"] = self.verify_context
        if cert is not None:
            options["cert"] = cert
        if task.get("proxy") is not None:
            options["proxy"] = task["proxy"]
        key = tuple((name, repr(value)) for name, value in options.items())
        if key not in self.clients:
            self.clients[key] = await self.stack.enter_async_context(self.httpx.AsyncClient(**options))
        client = self.clients[key]
        client.cookies.update(self.cookies)
        return client

    async def send(self, task: dict, base_url: str):
        client = await self.client(task)
        kwargs = _build_kwargs(task)
        for key in ("name", "verify", "cert"):
            kwargs.pop(key, None)
        kwargs["follow_redirects"] = kwargs.pop("allow_redirects", True)
        kwargs.setdefault("timeout", 10.0)
        url = task.get("request_url") or task.get("url")
        url = absolute_url(base_url, url)
        response = await client.request(str(task.get("method", "get")).upper(), url, **kwargs)
        # Share the actual CookieJar, including expiry/deletion, between this user's clients.
        self.cookies = client.cookies
        for other in self.clients.values():
            other.cookies.jar = self.cookies.jar
        return response


async def measure(pool: UserClientPool, task: dict) -> Attempt:
    entry, clock = pool.entry(task), time.monotonic()
    try:
        response = await pool.send(task, pool.base_url)
    except pool.httpx.HTTPError as error:
        entry["error_kind"] = "timeout" if isinstance(error, pool.httpx.TimeoutException) else "connection"
        outcome_error = error
    else:
        entry.update(status_code=str(response.status_code), response_length=len(response.content))
        outcome_error, assertions = judge_response(response, task)
        entry["assertions"] = assertions
        if outcome_error is not None:
            entry["error_kind"] = "assertion" if isinstance(outcome_error, AssertionError) else "http_status"
    entry["response_time_ms"] = (time.monotonic() - clock) * 1000
    entry["error"] = str(outcome_error) if outcome_error is not None else None
    return Attempt(entry, outcome_error)


def record_attempt(attempt: Attempt, run) -> None:
    """Store a request of this process and pass it on to exporters, guards and the master."""
    store_attempt(attempt, run)
    run.events.publish(attempt.entry, attempt.error)
    if run.outbox is not None:
        run.outbox.add(attempt.entry)


def store_attempt(attempt: Attempt, run) -> None:
    """Add a request to the records and to the results of ``run``."""
    failed = attempt.error is not None
    test_record_instance.add(attempt.entry, not failed)
    record_request(attempt.entry, "failed" if failed else "passed")
    (run.failures if failed else run.successes).append(attempt.entry)


def retry_policy(config: dict) -> AdaptiveRetryPolicy:
    names = {"transient": "transient_budget", "flaky": "flaky_budget", "permanent": "permanent_budget"}
    return AdaptiveRetryPolicy(
        classifier=_classify_native_error, **{names.get(key, key): value for key, value in config.items()}
    )


def _classify_native_error(error: BaseException) -> str:
    import httpx

    if isinstance(error, (httpx.NetworkError, httpx.TimeoutException, httpx.RemoteProtocolError)):
        return "transient"
    return classify_error(error)


async def execute_step(session, raw_task: dict, run) -> bool:
    """Perform one task in a user's session, with its retries; return whether every request passed in the end."""
    # Resolve once, keeping CSV/DB rows and idempotency values stable across retries.
    task = parameter_resolver.resolve(raw_task)
    passed = True
    for request in session.expand(task):
        passed = await _perform(session, request, run) and passed
        if run.worker_stop_requested():
            return passed
    await asyncio.sleep(_think_time_seconds(task.get("think_time")))
    return passed


async def _through_network(session, task: dict) -> Attempt:
    """Send one request, unless the installed network conditioner loses it."""
    conditioner = current_conditioner()
    if conditioner is None:
        return await session.measure(task)
    try:
        delay = conditioner.delay_for(task)
    except ConnectionError as lost:
        return Attempt({**session.entry(task), "response_time_ms": 0.0, "error": str(lost),
                        "error_kind": "connection"}, lost)
    await asyncio.sleep(delay)
    return await session.measure(task)


async def _perform(session, task: dict, run) -> bool:
    """Send one request until it passes or its retry policy gives up; return whether it passed."""
    throttle = task.get("throttle")
    policy = retry_policy(task["retry"]) if "retry" in task else None
    attempt_number = 0
    passed = False
    while not run.worker_stop_requested():
        if throttle:
            await run.throttle(throttle).acquire()
        async with run.semaphore:
            if run.worker_stop_requested():
                break
            attempt = await _through_network(session, task)
        record_attempt(attempt, run)
        passed = attempt.error is None
        attempt_number += 1
        if passed or policy is None or run.worker_stop_requested():
            break
        decision = policy.decide(attempt.error, attempt_number)
        if not decision.will_retry:
            break
        await asyncio.sleep(decision.delay_seconds)
    return passed
