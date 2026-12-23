import secrets
import time
from typing import Any, Callable, Dict, List, Optional

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import parameter_resolver
from je_load_density.utils.scenario.fsm import DEFAULT_MAX_STEPS, FsmRunner, StepResult, check_fsm
from je_load_density.utils.throttle.rps_throttle import get_throttle
from je_load_density.wrapper.event.step_outcome import StepOutcome, watch_step
from je_load_density.wrapper.user_template.request_executor import (
    _normalise_tasks,
    execute_task,
)


SCENARIO_MODES = frozenset({"sequence", "weighted", "conditional", "fsm"})


def _think_time_seconds(value: Any) -> float:
    if isinstance(value, (int, float)):
        return max(0.0, float(value))
    if isinstance(value, dict):
        low = float(value.get("min", 0))
        high = float(value.get("max", low))
        if high <= low:
            return max(0.0, low)
        # cryptographically-strong random in [low, high)
        span_ms = int((high - low) * 1000)
        if span_ms <= 0:
            return max(0.0, low)
        return low + secrets.randbelow(span_ms) / 1000.0
    return 0.0


def _apply_throttle(task: Dict[str, Any]) -> None:
    throttle = task.get("throttle")
    if not isinstance(throttle, dict):
        return
    rps = throttle.get("rps")
    if rps is None:
        return
    try:
        rps_value = float(rps)
    except (TypeError, ValueError):
        return
    key = str(throttle.get("key") or task.get("name") or "default")
    burst = throttle.get("burst")
    burst_value = int(burst) if burst is not None else None
    get_throttle(key, rps_value, burst=burst_value).acquire()


def _apply_think_time(task: Dict[str, Any]) -> None:
    seconds = _think_time_seconds(task.get("think_time"))
    if seconds > 0:
        time.sleep(seconds)


def _coerce_tasks_payload(raw_tasks: Any) -> Dict[str, Any]:
    """
    Accept the new dict form with mode and tasks, or a bare list/dict.
    Returns {"mode": "sequence|weighted|conditional|fsm", "tasks": [...], "max_steps": int}.
    """
    if isinstance(raw_tasks, dict) and "tasks" in raw_tasks and isinstance(raw_tasks.get("tasks"), (list, dict)):
        mode = str(raw_tasks.get("mode", "sequence")).lower()
        tasks = _normalise_tasks(raw_tasks.get("tasks"))
        return {"mode": mode, "tasks": tasks, "max_steps": raw_tasks.get("max_steps", DEFAULT_MAX_STEPS)}
    return {"mode": "sequence", "tasks": _normalise_tasks(raw_tasks), "max_steps": DEFAULT_MAX_STEPS}


def _condition_passes(task: Dict[str, Any]) -> bool:
    run_if = task.get("run_if")
    skip_if = task.get("skip_if")

    if run_if is not None and not _eval_condition(run_if):
        return False
    if skip_if is not None and _eval_condition(skip_if):
        return False
    return True


def _is_pair(value: Any) -> bool:
    return isinstance(value, list) and len(value) == 2


_FALSE_WORDS = frozenset({"", "false", "0", "no", "none", "null"})


def _truthy(value: Any) -> bool:
    """Truthiness of a resolved value.

    The resolver returns text, so a variable registered as ``False`` arrives as ``"False"``, and an
    unset one stays as its ``${...}`` placeholder; both count as false here, as do ``0``, ``no``,
    ``none``, ``null`` and blank text.
    """
    if isinstance(value, str):
        text = value.strip()
        if text.startswith("${") and text.endswith("}"):
            return False
        return text.lower() not in _FALSE_WORDS
    return bool(value)


_CONDITION_OPS = {
    "equals": lambda v: v[0] == v[1] if _is_pair(v) else False,
    "not_equals": lambda v: v[0] != v[1] if _is_pair(v) else False,
    "in": lambda v: (v[0] in (v[1] or [])) if _is_pair(v) else False,
    "truthy": _truthy,
}


def _eval_condition(expression: Any) -> bool:
    """
    Resolve a condition. Supports:
        bool / int                          -> truthy check
        "${var.x}"                          -> truthy after resolve
        {"equals": ["${var.x}", "ok"]}      -> equality
        {"not_equals": [...]}
        {"in": ["${var.x}", ["a", "b"]]}
        {"truthy": "${var.x}"}
    """
    if isinstance(expression, (bool, int)):
        return bool(expression)
    if isinstance(expression, str):
        return _truthy(parameter_resolver.resolve(expression))
    if not isinstance(expression, dict):
        return False
    for op, args in expression.items():
        handler = _CONDITION_OPS.get(op.lower())
        if handler is None:
            continue
        return handler(parameter_resolver.resolve(args))
    return False


def _pick_weighted(tasks: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    # Only a missing weight defaults to 1: "or 1" also turned an explicit 0 into 1.
    weights = [max(int(1 if t.get("weight") is None else t["weight"]), 0) for t in tasks]
    total = sum(weights)
    if total <= 0:
        return None
    pick = secrets.randbelow(total)
    cursor = 0
    for task, weight in zip(tasks, weights):
        cursor += weight
        if pick < cursor:
            return task
    return tasks[-1]


def check_scenario(raw_tasks: Any) -> None:
    """Raise ``ValueError`` for a scenario that could not run as written."""
    if not isinstance(raw_tasks, dict) or "tasks" not in raw_tasks:
        return
    payload = _coerce_tasks_payload(raw_tasks)
    if payload["mode"] not in SCENARIO_MODES:
        raise ValueError(f"Unknown scenario mode {payload['mode']!r}; choose from {', '.join(sorted(SCENARIO_MODES))}")
    if payload["mode"] == "fsm":
        check_fsm(payload["tasks"], payload["max_steps"])


def run_scenario(method_map: Dict[str, Any], raw_tasks: Any) -> None:
    """Run one pass of a scenario of HTTP tasks."""
    run_steps(raw_tasks, lambda task: execute_task(method_map, task))


def run_steps(raw_tasks: Any, execute: Callable[[Dict[str, Any]], Any]) -> None:
    """Run one pass of a scenario; ``execute`` performs a task and fires its request event."""
    payload = _coerce_tasks_payload(raw_tasks)
    tasks = payload["tasks"]
    if payload["mode"] == "fsm":
        journey = FsmRunner(tasks).begin(payload["max_steps"])
        while journey.task is not None:
            journey.advance(_run_step(execute, journey.task).value)
        return
    if payload["mode"] == "weighted" and tasks:
        chosen = _pick_weighted(tasks)
        tasks = [] if chosen is None else [chosen]
    for task in tasks:
        _run_step(execute, task)


def _apply_network_conditioner(task: Dict[str, Any]) -> None:
    from je_load_density.utils.reliability.network_conditioner import (
        current_conditioner,
    )
    conditioner = current_conditioner()
    if conditioner is not None:
        conditioner.apply(task)


def _attempt(execute: Callable[[Dict[str, Any]], Any], task: Dict[str, Any], step: StepOutcome) -> None:
    """Execute a task once and raise the error its request reported."""
    step.error = None
    execute(task)
    if step.error is not None:
        raise step.error


def _execute_with_optional_retry(execute: Callable[[Dict[str, Any]], Any], task: Dict[str, Any],
                                 step: StepOutcome) -> None:
    policy_config = task.get("retry")
    if not isinstance(policy_config, dict):
        _attempt(execute, task, step)
        return
    from je_load_density.utils.reliability.adaptive_retry import (
        AdaptiveRetryPolicy,
        run_with_retry,
    )
    policy = AdaptiveRetryPolicy(
        transient_budget=int(policy_config.get("transient", 5)),
        flaky_budget=int(policy_config.get("flaky", 2)),
        permanent_budget=int(policy_config.get("permanent", 0)),
        base_delay=float(policy_config.get("base_delay", 0.1)),
        max_delay=float(policy_config.get("max_delay", 5.0)),
        backoff_factor=float(policy_config.get("backoff_factor", 2.0)),
        jitter=float(policy_config.get("jitter", 0.25)),
    )
    # Resolve once: a retry repeats the same request instead of moving on to the next CSV row.
    resolved = parameter_resolver.resolve(task)
    run_with_retry(lambda: _attempt(execute, resolved, step), policy=policy)


def _run_step(execute: Callable[[Dict[str, Any]], Any], task: Dict[str, Any]) -> StepResult:
    if not _condition_passes(task):
        return StepResult.SKIPPED
    _apply_throttle(task)
    with watch_step() as step:
        try:
            _apply_network_conditioner(task)
            _execute_with_optional_retry(execute, task, step)
        except Exception as error:
            if error is not step.error:
                load_density_logger.error(f"scenario step failed: {error!r}")
                step.error = error
    _apply_think_time(task)
    return StepResult.SUCCESS if step.error is None else StepResult.FAILURE
