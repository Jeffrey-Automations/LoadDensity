import json as json_module
from typing import Any, Dict, Iterable, List, Optional, Tuple

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import parameter_resolver

_REQUEST_KW = (
    "params", "headers", "cookies", "json", "data",
    "timeout", "allow_redirects", "verify", "files",
    "cert",
)


def _build_kwargs(task: Dict[str, Any]) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {}
    for key in _REQUEST_KW:
        if key in task and task[key] is not None:
            kwargs[key] = task[key]

    client_cert = task.get("client_cert")
    if client_cert is not None and "cert" not in kwargs:
        kwargs["cert"] = client_cert

    auth = task.get("auth")
    if isinstance(auth, dict):
        auth_type = str(auth.get("type", "")).lower()
        if auth_type == "basic":
            kwargs["auth"] = (auth.get("username", ""), auth.get("password", ""))
        elif auth_type == "bearer":
            headers = dict(kwargs.get("headers") or {})
            headers["Authorization"] = f"Bearer {auth.get('token', '')}"
            kwargs["headers"] = headers

    name = task.get("name")
    if name:
        kwargs["name"] = name

    return kwargs


def _assert_status_code(response: Any, assertion: Dict[str, Any]) -> Optional[str]:
    target = assertion.get("value")
    actual = getattr(response, "status_code", None)
    if int(actual) != int(target):
        return f"status_code expected {target}, got {actual}"
    return None


def _assert_contains(response: Any, assertion: Dict[str, Any]) -> Optional[str]:
    target = assertion.get("value")
    text = getattr(response, "text", "") or ""
    if str(target) not in text:
        return f"body does not contain {target!r}"
    return None


def _assert_not_contains(response: Any, assertion: Dict[str, Any]) -> Optional[str]:
    target = assertion.get("value")
    text = getattr(response, "text", "") or ""
    if str(target) in text:
        return f"body unexpectedly contains {target!r}"
    return None


def _assert_json_path(response: Any, assertion: Dict[str, Any]) -> Optional[str]:
    path = assertion.get("path", "")
    expected = assertion.get("value")
    actual = _resolve_json_path(response, path)
    if actual != expected:
        return f"json_path {path} expected {expected!r}, got {actual!r}"
    return None


def _assert_header(response: Any, assertion: Dict[str, Any]) -> Optional[str]:
    target = assertion.get("value")
    header_name = assertion.get("name", "")
    headers = getattr(response, "headers", {}) or {}
    if headers.get(header_name) != target:
        return f"header {header_name} expected {target!r}, got {headers.get(header_name)!r}"
    return None


_ASSERTION_HANDLERS = {
    "status_code": _assert_status_code,
    "contains": _assert_contains,
    "not_contains": _assert_not_contains,
    "json_path": _assert_json_path,
    "header": _assert_header,
}


def _check_assertions(response: Any, assertions: Iterable[Dict[str, Any]]) -> Tuple[bool, Optional[str]]:
    for assertion in assertions:
        kind = str(assertion.get("type", "")).lower()
        handler = _ASSERTION_HANDLERS.get(kind)
        # A misspelt type must not pass for a check that held.
        reason = handler(response, assertion) if handler else f"unknown assertion type {kind!r}"
        if reason is not None:
            return False, reason
    return True, None


def _expects_status(assertions: Iterable[Dict[str, Any]]) -> bool:
    """Tell whether the task itself says which status is right."""
    return any(str(assertion.get("type", "")).lower() == "status_code" for assertion in assertions)


def judge_response(response: Any, task: Dict[str, Any]) -> Tuple[Optional[Exception], List[Dict[str, Any]]]:
    """Check a response that arrived, and extract from it when it is right.

    Return why the request failed, or ``None``, and the outcome of each assertion. A status of 400 or
    more is a failure unless the task's own ``status_code`` assertion expects it.
    """
    assertions = task.get("assertions") or []
    results, error = [], None
    for assertion in assertions:
        passed, reason = _check_assertions(response, [assertion])
        results.append({"type": assertion["type"], "passed": passed})
        if not passed and error is None:
            error = AssertionError(reason)
    if error is None and response.status_code >= 400 and not _expects_status(assertions):
        error = RuntimeError(f"HTTP {response.status_code}")
    if error is None:
        missing = _apply_extractors(response, task.get("extract") or [])
        error = AssertionError(missing) if missing else None
    return error, results


def _resolve_json_path(response: Any, path: str) -> Any:
    try:
        body = response.json()
    except Exception:
        return None
    cursor: Any = body
    for part in path.split("."):
        if not part:
            continue
        if isinstance(cursor, list):
            try:
                cursor = cursor[int(part)]
                continue
            except (ValueError, IndexError):
                return None
        if isinstance(cursor, dict):
            cursor = cursor.get(part)
            if cursor is None:
                return None
        else:
            return None
    return cursor


def _extracted_value(response: Any, extractor: Dict[str, Any]) -> Any:
    kind = str(extractor.get("from", "json_path")).lower()
    if kind == "json_path":
        return _resolve_json_path(response, extractor.get("path", ""))
    if kind == "header":
        return (getattr(response, "headers", {}) or {}).get(extractor.get("name", ""))
    if kind == "status_code":
        return getattr(response, "status_code", None)
    return None


def _apply_extractors(response: Any, extractors: Iterable[Dict[str, Any]]) -> Optional[str]:
    """Store what the response holds; return which ``required`` values it does not hold, if any."""
    missing = []
    for extractor in extractors:
        var_name = extractor.get("var")
        if not var_name:
            continue
        value = _extracted_value(response, extractor)
        if value is None:
            if extractor.get("required"):
                missing.append(var_name)
        elif extractor.get("scope", "var") == "session":
            parameter_resolver.register_session_variable(var_name, value)
        else:
            parameter_resolver.register_variable(var_name, value)
    return f"response has no value for {', '.join(missing)}" if missing else None


def _normalise_tasks(raw_tasks: Any) -> List[Dict[str, Any]]:
    """
    Accepts either:
        {"get": {...}, "post": {...}}  - legacy single-method-per-task
        [{"method": "get", ...}, ...]   - new list-of-tasks form
    Returns a normalised list with explicit "method".
    """
    if isinstance(raw_tasks, list):
        result = []
        for item in raw_tasks:
            if isinstance(item, dict):
                result.append(dict(item))
        return result
    if isinstance(raw_tasks, dict):
        return [{"method": method, **(payload if isinstance(payload, dict) else {})}
                for method, payload in raw_tasks.items()]
    return []


def execute_task(method_map: Dict[str, Any], task: Dict[str, Any]) -> None:
    """
    Resolve placeholders, execute one request, run assertions, and apply extractors.
    """
    resolved = parameter_resolver.resolve(task)

    method = str(resolved.get("method", "")).lower()
    request_url = resolved.get("request_url") or resolved.get("url")
    if not method or not request_url:
        return

    http_method = method_map.get(method)
    if http_method is None:
        load_density_logger.warning(f"unsupported HTTP method: {method}")
        return

    kwargs = _build_kwargs(resolved)
    assertions = resolved.get("assertions") or []
    extractors = resolved.get("extract") or []

    if not assertions and not extractors:
        http_method(request_url, **kwargs)
        return

    catch_kwargs = dict(kwargs)
    catch_kwargs["catch_response"] = True
    with http_method(request_url, **catch_kwargs) as response:
        ok, reason = _check_assertions(response, assertions)
        if ok:
            reason = _apply_extractors(response, extractors)
        if reason is not None:
            response.failure(reason)
        elif _expects_status(assertions):
            response.success()
        # Otherwise Locust decides: without a status check of the task, no answer and 4xx/5xx are failures.


def execute_tasks(method_map: Dict[str, Any], raw_tasks: Any) -> None:
    for task in _normalise_tasks(raw_tasks):
        try:
            execute_task(method_map, task)
        except Exception as error:
            load_density_logger.error(f"task execution failed: {error!r}")


def task_body_as_json(body: Any) -> str:
    if isinstance(body, (dict, list)):
        return json_module.dumps(body)
    return str(body)
