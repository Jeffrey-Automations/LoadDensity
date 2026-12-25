"""Scheduler selection without importing or patching the unselected engine."""

import asyncio
import os
from typing import Any, Dict, Mapping, Optional

from je_load_density.utils.load_shapes.locust_loader import load_locust
from je_load_density.utils.parameterization import get_resolver, register_variables, use_resolver
from je_load_density.utils.test_record.run_state import name_targets, target_name
from je_load_density.utils.test_record.test_record_class import test_record_instance
from je_load_density.wrapper.user_template.scenario_runner import _coerce_tasks_payload

_CONNECTION_SETTINGS = frozenset({"host", "base_url", "connection"})
_ROLE_VARIABLE = "LOAD_DENSITY_RUNNER_MODE"
# What the environment sets for each role: the option, its variable, and the value without one.
_ROLE_OPTIONS = {
    "local": (),
    "master": (("master_bind_host", None, "*"), ("master_bind_port", "LOAD_DENSITY_MASTER_PORT", None),
               ("expected_workers", "LOAD_DENSITY_EXPECTED_WORKERS", None)),
    "worker": (("master_host", "LOAD_DENSITY_MASTER_HOST", None), ("master_port", "LOAD_DENSITY_MASTER_PORT", None)),
}


def start_test(
    user_detail_dict: Dict[str, Any],
    user_count: int = 50,
    spawn_rate: int = 10,
    test_time: Optional[int] = 60,
    web_ui_dict: Optional[Dict[str, Any]] = None,
    runner_mode: str = "local",
    load_shape: Optional[str] = None,
    shape_config: Optional[Dict[str, Any]] = None,
    **kwargs,
) -> Dict[str, Any]:
    """Select Locust (default) or the native asyncio engine with the legacy signature.

    ``preflight=True`` connects to every target once before users start and raises
    ``PreflightError`` when one cannot be reached. A mapping sets ``targets`` and ``timeout``.
    ``fresh_records=True`` forgets the records of earlier runs in this process, so that reports
    made afterwards cover this run only.
    ``host`` and ``connection`` may hold ``${env...}`` and ``${var...}`` placeholders, which are filled
    in once. The returned ``user_detail`` shows them as they were given.
    ``LOAD_DENSITY_RUNNER_MODE`` in the environment decides ``runner_mode`` instead of the argument, so
    that a master and its workers can run the same action file.
    """
    runner_mode, kwargs = _role_from_environment(runner_mode, kwargs)
    engine = kwargs.pop("engine", "locust")
    if engine not in {"locust", "asyncio"}:
        raise ValueError(f"Unsupported engine: {engine!r}")
    fresh_records = kwargs.pop("fresh_records", False)
    if not isinstance(fresh_records, bool):
        raise ValueError("fresh_records must be true or false")
    given_detail = user_detail_dict
    user_detail_dict, kwargs = _fill_connection_settings(user_detail_dict, kwargs)
    _check_reachable(kwargs.pop("preflight", None), user_detail_dict, engine, runner_mode, kwargs)
    if fresh_records:
        test_record_instance.clear_records()
    arguments = (
        user_detail_dict,
        user_count,
        spawn_rate,
        test_time,
        web_ui_dict,
        runner_mode,
        load_shape,
        shape_config,
    )
    if engine == "locust":
        load_locust()
        from je_load_density.wrapper.start_wrapper.locust_start import start_test as start_locust

        with target_name(_locust_target(user_detail_dict, kwargs)):
            result = start_locust(*arguments, **kwargs)
    else:
        result = _start_native(arguments, kwargs)
    return {**result, "user_detail": given_detail}


def _role_from_environment(runner_mode: str, options: dict) -> tuple[str, dict]:
    """Return the runner mode and the options of the role that the environment gives this process, if any."""
    role = os.environ.get(_ROLE_VARIABLE)
    if not role:
        return runner_mode, options
    if role not in _ROLE_OPTIONS:
        raise ValueError(f"{_ROLE_VARIABLE} must be local, master or worker")
    given = dict(options)
    for option, variable, default in _ROLE_OPTIONS[role]:
        value = os.environ.get(variable) if variable else default
        if value:
            given[option] = int(value) if option in {"master_bind_port", "master_port", "expected_workers"} else value
    return role, given


def _fill_connection_settings(detail: dict, options: dict) -> tuple[dict, dict]:
    """Return both with the variables and environment values that say where and how users connect."""
    resolver = get_resolver().fork()
    with use_resolver(resolver):
        register_variables(options.get("variables") or {})

    def fill(value: Any) -> Any:
        if isinstance(value, str):
            known = resolver.resolve_static(value)
            return value if known is None else known
        if isinstance(value, Mapping):
            return {key: fill(item) for key, item in value.items()}
        return value

    def filled(settings: Mapping[str, Any]) -> dict:
        return {key: fill(value) if key in _CONNECTION_SETTINGS else value for key, value in settings.items()}

    detail = filled(detail)
    if isinstance(detail.get("users"), list):
        detail["users"] = [filled(entry) if isinstance(entry, Mapping) else entry for entry in detail["users"]]
    return detail, filled(options)


def _locust_target(detail: dict, options: dict) -> str:
    """Name the hosts of a Locust run, whose environment does not know the tasks of its users."""
    from je_load_density.utils.reliability.preflight import describe_workloads

    resolver = get_resolver().fork()
    with use_resolver(resolver):
        register_variables(options.get("variables") or {})
    return name_targets(((workload.host, _coerce_tasks_payload(workload.tasks)["tasks"])
                         for workload in describe_workloads(detail, options)), resolver.resolve_static)


def _check_reachable(option: Any, detail: dict, engine: str, runner_mode: str, options: dict) -> None:
    # A master sends no requests; its workers check the targets from where they run.
    if not option or runner_mode == "master":
        return
    from je_load_density.utils.reliability.preflight import describe_workloads, preflight

    preflight(option, describe_workloads(detail, options), engine=engine, variables=options.get("variables"))


def _start_native(arguments: tuple, options: dict) -> dict:
    detail, users, rate, duration, web_ui, mode, shape, shape_config = arguments
    allowed = {"users"} if "users" in detail else {"user", "host", "base_url", "connection"}
    if set(detail) - allowed:
        raise ValueError(f"Unsupported native user configuration: {sorted(set(detail) - allowed)}")
    if web_ui:
        raise ValueError("Native asyncio does not provide the Locust web UI")
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        pass
    else:
        raise RuntimeError("Use await run_async_load() inside an active asyncio event loop")
    from je_load_density.engine.asyncio_engine import run_async_load

    tasks = options.pop("tasks", None)
    options.pop("distributed_records", None)  # for Locust: here a master always collects the records
    if "users" in detail:
        options["user_mix"] = detail["users"]
    else:
        options["user"] = detail.get("user", "fast_http_user")
    if "connection" in detail:
        options.setdefault("connection", detail["connection"])
    host = options.pop("host", None) or detail.get("host") or detail.get("base_url") or ""
    options.setdefault("base_url", host)
    result = asyncio.run(
        run_async_load(
            tasks,
            users,
            duration,
            spawn_rate=rate,
            runner_mode=mode,
            load_shape=shape,
            shape_config=shape_config,
            **options,
        )
    )
    return {
        **({"distributed_health": result["distributed_health"]} if mode == "master" else {}),
        "user_detail": detail,
        "user_count": users,
        "spawn_rate": rate,
        "test_time": duration,
        "web_ui": web_ui,
        "runner_mode": mode,
        "engine": "asyncio",
        "state": result["state"],
        "summary": result["summary"],
    }
