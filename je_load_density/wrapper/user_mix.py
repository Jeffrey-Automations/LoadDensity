"""Build the Locust user classes of a test that mixes several kinds of users."""

from collections.abc import Mapping
from typing import Any

from locust import User

from je_load_density.engine.user_types import HTTP_USERS
from je_load_density.utils.parameterization import register_csv_sources, register_db_sources, register_variables
from je_load_density.utils.scenario.user_mix_rules import SHARED_ONLY, check_user_mix
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template.scenario_runner import _coerce_tasks_payload, check_scenario


def build_user_mix(entries: Any, registry: Mapping[str, Mapping[str, Any]],
                   shared: Mapping[str, Any]) -> list[type[User]]:
    """Return one class per entry of ``users``, each with its own settings.

    An entry has ``user`` (a key of ``registry``), ``weight`` (1 by default) and the settings that
    ``start_test`` takes for a single user type, such as ``tasks`` or ``host``. ``shared`` holds
    the settings given to ``start_test`` itself; an entry's own ones win.
    """
    check_user_mix(entries, registry)
    register_variables(shared.get("variables") or {})
    register_csv_sources(shared.get("csv_sources") or [])
    register_db_sources(shared.get("db_sources") or [])
    defaults = {key: value for key, value in shared.items() if key not in SHARED_ONLY}
    return [_user_class(index, entry, registry, defaults) for index, entry in enumerate(entries)]


def _user_class(index: int, entry: Mapping[str, Any], registry: Mapping[str, Mapping[str, Any]],
                defaults: Mapping[str, Any]) -> type[User]:
    user_type = entry["user"]
    settings = type(locust_wrapper_proxy.user_dict[user_type])()
    options = {key: value for key, value in entry.items() if key not in {"user", "weight"}}
    check_scenario(options.get("tasks", defaults.get("tasks")))
    with locust_wrapper_proxy.select(user_type, settings):
        base = registry[user_type]["init"]({"user": user_type}, **with_connection(user_type, {**defaults, **options}))

    class MixedUser(base):
        """The template with this entry's settings selected wherever its code runs."""

        host = options.get("host") or defaults.get("host") or base.host
        weight = entry.get("weight", 1)

        def __init__(self, environment: Any) -> None:
            with locust_wrapper_proxy.select(user_type, settings):
                super().__init__(environment)

        def run(self) -> None:
            # Locust runs every user in a greenlet of its own, so the selection stays with this user.
            with locust_wrapper_proxy.select(user_type, settings):
                super().run()

    # Locust tells classes apart by name, and a master sends those names to its workers.
    MixedUser.__name__ = MixedUser.__qualname__ = f"{base.__name__}_{index + 1}"
    return MixedUser


def with_connection(user_type: str, options: dict[str, Any]) -> dict[str, Any]:
    """Return ``options`` with ``connection`` as default fields of every task, for types whose settings lack it."""
    connection = options.get("connection")
    if not connection or user_type in HTTP_USERS or hasattr(locust_wrapper_proxy.user_dict[user_type], "connection"):
        return options
    payload = _coerce_tasks_payload(options.get("tasks"))
    return {**options, "tasks": {**payload, "tasks": [{**connection, **task} for task in payload["tasks"]]}}


def with_host(base: type[User], host: str | None) -> type[User]:
    """Return a class of the same name whose users go to ``host`` when a step names no server; ``base`` without one."""
    return type(base)(base.__name__, (base,), {"__module__": base.__module__, "host": host}) if host else base
