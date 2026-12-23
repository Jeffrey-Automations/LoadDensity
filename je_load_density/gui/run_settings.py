"""What the user asks for in the window, checked and explained without Qt."""

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ACTION_FILE_SUFFIXES = (".json", ".yaml", ".yml")
HTTP_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS")
USER_TYPE = "fast_http_user"


def address_problem(address: str) -> str | None:
    """Name what is wrong with the target address, as a key of the language files."""
    if not address:
        return "problem_address_missing"
    try:
        parts = urlsplit(address)
        usable = parts.scheme in {"http", "https"} and bool(parts.hostname) and parts.port != 0
    except ValueError:
        usable = False
    return None if usable else "problem_address_form"


def action_file_problem(path: str) -> str | None:
    """Name what is wrong with the chosen action file, as a key of the language files."""
    if not path:
        return "problem_file_missing"
    if not Path(path).is_file():
        return "problem_file_not_found"
    return None if Path(path).suffix.lower() in ACTION_FILE_SUFFIXES else "problem_file_type"


@dataclass(frozen=True)
class RunSettings:
    """One run: either a single address under a load, or an action file that brings its own load."""

    address: str = ""
    method: str = "GET"
    users: int = 1
    spawn_rate: int = 1
    duration: int = 10
    engine: str = "locust"
    action_file: str = ""

    @property
    def ramp_seconds(self) -> float:
        """Seconds until every user has started."""
        return self.users / self.spawn_rate

    @property
    def reached_users(self) -> int:
        """Users that have started when the run ends."""
        return min(self.users, self.spawn_rate * self.duration)

    def planned_load(self) -> list[tuple[float, float]]:
        """Outline the load over time; an action file only shows its load while it runs."""
        if self.action_file:
            return []
        full = min(self.ramp_seconds, self.duration)
        return [(0, 0), (full, self.reached_users), (self.duration, self.reached_users), (self.duration, 0)]

    def worker_arguments(self) -> dict[str, object]:
        """Arguments of the supervising thread."""
        return {"request_url": self.address, "test_duration": self.duration, "user_count": self.users,
                "spawn_rate": self.spawn_rate, "http_method": self.method.lower(), "engine": self.engine,
                "action_file": self.action_file}

    def as_actions(self) -> dict[str, list]:
        """Write the run as an action file, for the command line, CI or a longer script."""
        return {"load_density": [["LD_start_test", {
            "user_detail_dict": {"user": USER_TYPE}, "user_count": self.users, "spawn_rate": self.spawn_rate,
            "test_time": self.duration, "engine": self.engine,
            "tasks": {self.method.lower(): {"request_url": self.address}}}]]}
