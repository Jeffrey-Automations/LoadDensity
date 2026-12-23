"""Build the Locust user classes of a test that mixes several kinds of users."""

from collections.abc import Mapping
from typing import Any

from locust import User

from je_load_density.utils.parameterization import register_csv_sources, register_db_sources, register_variables
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template.scenario_runner import check_scenario

_SHARED_ONLY = frozenset({"variables", "csv_sources", "db_sources"})


def build_user_mix(entries: Any, registry: Mapping[str, Mapping[str, Any]],
                   shared: Mapping[str, Any]) -> list[type[User]]:
    """Return one class per entry of ``users``, each with its own settings.

    An entry has ``user`` (a key of ``registry``), ``weight`` (1 by default) and the settings that
    ``start_test`` takes for a single user type, such as ``tasks`` or ``host``. ``shared`` holds
    the settings given to ``start_test`` itself; an entry's own ones win.
    """
    if not isinstance(entries, list) or not entries:
        raise ValueError("users must be a non-empty list")
    for index, entry in enumerate(entries):
        _validate(index, entry, registry)
    register_variables(shared.get("variables") or {})
    register_csv_sources(shared.get("csv_sources") or [])
    register_db_sources(shared.get("db_sources") or [])
    defaults = {key: value for key, value in shared.items() if key not in _SHARED_ONLY}
    return [_user_class(index, entry, registry, defaults) for index, entry in enumerate(entries)]


def _validate(index: int, entry: Any, registry: Mapping[str, Any]) -> None:
    if not isinstance(entry, Mapping) or entry.get("user") not in registry:
        raise ValueError(f"users[{index}] needs a supported user type in user")
    weight = entry.get("weight", 1)
    if isinstance(weight, bool) or not isinstance(weight, int) or weight < 1:
        raise ValueError(f"users[{index}].weight must be a positive integer")
    misplaced = _SHARED_ONLY & set(entry)
    if misplaced:
        raise ValueError(f"users[{index}]: give {', '.join(sorted(misplaced))} to start_test, all users share them")


def _user_class(index: int, entry: Mapping[str, Any], registry: Mapping[str, Mapping[str, Any]],
                defaults: Mapping[str, Any]) -> type[User]:
    user_type = entry["user"]
    settings = type(locust_wrapper_proxy.user_dict[user_type])()
    options = {key: value for key, value in entry.items() if key not in {"user", "weight"}}
    check_scenario(options.get("tasks", defaults.get("tasks")))
    with locust_wrapper_proxy.select(user_type, settings):
        base = registry[user_type]["init"]({"user": user_type}, **{**defaults, **options})

    class MixedUser(base):
        """The template with this entry's settings selected wherever its code runs."""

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
