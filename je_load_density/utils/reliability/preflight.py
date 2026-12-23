"""Check that the targets of a test can be reached before its users start."""

import os
import socket
import ssl
import urllib.request
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin, urlsplit

from je_load_density.utils.exception.exceptions import LoadDensityTestException
from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import ParameterResolver, get_resolver, register_variables, use_resolver
from je_load_density.wrapper.user_template.scenario_runner import _coerce_tasks_payload

DEFAULT_TIMEOUT_SECONDS = 5.0
_DEFAULT_PORTS = {"http": 80, "https": 443, "ws": 80, "wss": 443}
_HTTP_USERS = frozenset({"http_user", "fast_http_user", "async_http_user"})
_OPTIONS = frozenset({"targets", "timeout"})


class PreflightError(LoadDensityTestException):
    """A target could not be reached, so the test was not started."""


@dataclass(frozen=True)
class Target:
    """One endpoint, and how the engine under test would connect to it."""

    host: str
    port: int
    scheme: str = "tcp"
    tls: ssl.SSLContext | None = None

    def __str__(self) -> str:
        host = f"[{self.host}]" if ":" in self.host else self.host
        return f"{self.scheme}://{host}:{self.port}"

    def problem(self, timeout: float) -> str | None:
        """Connect once; return what failed, or ``None`` when the target answers."""
        try:
            socket.getaddrinfo(self.host, self.port, type=socket.SOCK_STREAM)
        except (OSError, UnicodeError) as error:
            return f"host name lookup failed: {error}"
        try:
            connection = socket.create_connection((self.host, self.port), timeout=timeout)
        except OSError as error:
            return f"connection failed: {error}"
        with connection:
            if self.tls is None:
                return None
            try:
                with self.tls.wrap_socket(connection, server_hostname=self.host):
                    return None
            except (OSError, ValueError) as error:
                return f"TLS handshake failed: {error}"


def check_targets(targets: Iterable[Target], timeout: float = DEFAULT_TIMEOUT_SECONDS) -> None:
    """Connect to every target once and raise :class:`PreflightError` naming all that failed."""
    problems = [f"{target}: {problem}" for target in targets if (problem := target.problem(timeout)) is not None]
    if problems:
        raise PreflightError("Preflight failed, the test was not started. " + "; ".join(problems))


@dataclass(frozen=True)
class Workload:
    """The tasks of one user type, and the host its relative URLs belong to."""

    user: str
    tasks: Any
    host: str = ""


def describe_workloads(user_detail: Mapping[str, Any], options: Mapping[str, Any]) -> list[Workload]:
    """List what the arguments of ``start_test`` make users do."""
    entries = user_detail.get("users", [user_detail])
    return [
        Workload(str(entry.get("user", "fast_http_user")), entry.get("tasks", options.get("tasks")),
                 str(entry.get("host") or entry.get("base_url") or options.get("host")
                     or options.get("base_url") or ""))
        for entry in (entries if isinstance(entries, list) else []) if isinstance(entry, Mapping)
    ]


def preflight(option: Any, workloads: Iterable[Workload], *, engine: str = "locust",
              variables: Mapping[str, Any] | None = None) -> None:
    """Check the hosts of ``workloads`` as ``start_test(preflight=...)`` asks for.

    ``option`` is ``True`` or a mapping with ``targets`` (URLs to check instead of the ones in the
    tasks) and ``timeout`` (seconds per target). A host that depends on CSV, database or other
    per-request data is skipped; when nothing is left to check, that is an error too.
    """
    if option is None or option is False:
        return
    settings = _settings(option)
    resolver = get_resolver().fork()
    with use_resolver(resolver):
        register_variables(dict(variables or {}))
    explicit = settings.get("targets")
    if explicit:
        first = next(iter(workloads), Workload("fast_http_user", None))
        workloads = [Workload(first.user, [{"url": url} for url in explicit])]
    targets = list(dict.fromkeys(target for workload in workloads
                                 for target in _collect(workload, engine, resolver)))
    if not targets:
        raise PreflightError("Preflight found no host it can check; name them in preflight.targets, "
                             'for example {"targets": ["tcp://broker.example:1883"]}')
    check_targets(targets, settings.get("timeout", DEFAULT_TIMEOUT_SECONDS))
    load_density_logger.info(f"preflight passed: {', '.join(str(target) for target in targets)}")


def _settings(option: Any) -> Mapping[str, Any]:
    if option is True:
        return {}
    if not isinstance(option, Mapping) or set(option) - _OPTIONS:
        raise ValueError("preflight must be true, false or a mapping with targets and timeout")
    targets, timeout = option.get("targets", []), option.get("timeout", DEFAULT_TIMEOUT_SECONDS)
    if not isinstance(targets, list) or not all(isinstance(url, str) and "://" in url for url in targets):
        raise ValueError("preflight.targets must be a list of URLs such as tcp://host:port")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not 0 < timeout < float("inf"):
        raise ValueError("preflight.timeout must be a positive number of seconds")
    return option


def _steps(tasks: Any) -> list[Mapping[str, Any]]:
    return [task for task in _coerce_tasks_payload(tasks)["tasks"] if isinstance(task, Mapping)]


def _collect(workload: Workload, engine: str, resolver: ParameterResolver) -> list[Target]:
    trust = _Trust(engine, workload.user)
    base = workload.host or trust.default_base
    targets: dict[tuple, Target] = {}
    for step in _steps(workload.tasks):
        written = step.get("request_url") or step.get("url")
        url = resolver.resolve_static(urljoin(base, written)) if isinstance(written, str) else None
        proxy = resolver.resolve_static(step["proxy"]) if isinstance(step.get("proxy"), str) else None
        if url is None or (step.get("proxy") and proxy is None):
            load_density_logger.info("preflight skipped a step whose host is only known per request")
            continue
        target = trust.target(url, step, proxy)
        if target is not None:
            targets.setdefault((target.scheme, target.host, target.port, repr(step.get("verify"))), target)
    return list(targets.values())


class _Trust:
    """Connect the way the selected client does: its proxies and its certificate checks."""

    def __init__(self, engine: str, user: str) -> None:
        self.native = engine == "asyncio"
        self.user = user
        self.http = self.native or user in _HTTP_USERS
        # Locust's fast client reads no proxy settings and accepts every certificate.
        self.fast = not self.native and user == "fast_http_user"
        self.default_base = "http://localhost" if self.http and not self.native else ""

    def target(self, url: str, step: Mapping[str, Any], proxy: str | None) -> Target | None:
        proxy = proxy if self.native else None
        through = proxy or self._environment_proxy(url)
        address = _address(through or url)
        if address is None:
            return None
        if through:
            return Target(*address, scheme="proxy")
        scheme = urlsplit(url).scheme.lower()
        tls = self._context(step) if self.http and scheme == "https" else None
        return Target(*address, scheme=scheme, tls=tls)

    def _environment_proxy(self, url: str) -> str | None:
        parts = urlsplit(url)
        scheme = parts.scheme.lower()
        if not self.http or self.fast or scheme not in {"http", "https"}:
            return None
        if urllib.request.proxy_bypass(parts.hostname or ""):
            return None
        proxies = urllib.request.getproxies()
        return proxies.get(scheme) or proxies.get("all")

    def _context(self, step: Mapping[str, Any]) -> ssl.SSLContext:
        # The httpx-based Locust user has no per-step TLS options.
        verify = True if self.user == "async_http_user" and not self.native else step.get("verify", True)
        if isinstance(verify, ssl.SSLContext):
            return verify
        if self.fast or verify is False:
            return _accept_any_certificate()
        context = _context_for(verify if isinstance(verify, str) else self._default_roots())
        certificate = step.get("cert", step.get("client_cert"))
        if certificate:
            files = [certificate] if isinstance(certificate, str) else list(certificate)
            context.load_cert_chain(*files)
        return context

    def _default_roots(self) -> str | None:
        """The asyncio engine trusts the system's store; ``requests`` and ``httpx`` bring certifi."""
        if self.native:
            return None
        configured = os.environ.get("REQUESTS_CA_BUNDLE") or os.environ.get("CURL_CA_BUNDLE")
        if configured and self.user == "http_user":
            return configured
        import certifi

        return certifi.where()


def _context_for(roots: str | None) -> ssl.SSLContext:
    if roots is not None and os.path.isdir(roots):
        return ssl.create_default_context(capath=roots)
    return ssl.create_default_context(cafile=roots)


def _accept_any_certificate() -> ssl.SSLContext:
    """Match a client that was told not to verify; no request data is ever sent on this connection."""
    context = ssl.create_default_context()
    context.check_hostname = False
    context.verify_mode = ssl.CERT_NONE
    return context


def _address(url: str) -> tuple[str, int] | None:
    try:
        parts = urlsplit(url if "://" in url else f"//{url}")
        port = parts.port or _DEFAULT_PORTS.get(parts.scheme.lower())
    except ValueError as error:
        raise PreflightError("Preflight failed, the test was not started. A target URL is invalid") from error
    return (parts.hostname, port) if parts.hostname and port else None
