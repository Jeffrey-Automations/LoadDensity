"""The form of a test that mixes several kinds of users, for both engines."""

from collections.abc import Collection, Mapping
from typing import Any

# All users of a test share these, so they belong to start_test itself.
SHARED_ONLY = frozenset({"variables", "csv_sources", "db_sources"})


def check_user_mix(entries: Any, supported: Collection[str]) -> None:
    """Raise ``ValueError`` unless ``entries`` is a list of user types with their weights and settings."""
    if not isinstance(entries, list) or not entries:
        raise ValueError("users must be a non-empty list")
    for index, entry in enumerate(entries):
        _check_entry(index, entry, supported)


def _check_entry(index: int, entry: Any, supported: Collection[str]) -> None:
    if not isinstance(entry, Mapping) or entry.get("user") not in supported:
        raise ValueError(f"users[{index}] needs a supported user type in user")
    weight = entry.get("weight", 1)
    if isinstance(weight, bool) or not isinstance(weight, int) or weight < 1:
        raise ValueError(f"users[{index}].weight must be a positive integer")
    misplaced = SHARED_ONLY & set(entry)
    if misplaced:
        raise ValueError(f"users[{index}]: give {', '.join(sorted(misplaced))} to start_test, all users share them")
