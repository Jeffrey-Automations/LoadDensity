"""
SQL DB user template.

Each task entry::

    {"method": "execute", "sql": "SELECT 1", "params": {...},
     "name": "smoke", "expect_rows": 1}
    {"method": "execute", "sql": "INSERT ...", "commit": true}

Without ``commit`` the changes of a statement are rolled back after it was measured.

Uses SQLAlchemy (soft-dep). The database is the ``connection_string`` of the step or of the ``connection``
dict, that of ``start_test(connection_string=...)``, or ``host``.
"""

import time
from typing import Any, Dict, Optional

from locust import User, between, task

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import (
    parameter_resolver,
    register_csv_sources,
    register_variables,
)
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template._common import (
    request_start_epoch,
    run_template_tasks,
    with_connection_defaults,
)


def set_wrapper_sql_user(user_detail_dict: Dict[str, Any], **kwargs) -> type:
    if isinstance(kwargs.get("variables"), dict):
        register_variables(kwargs["variables"])
    if isinstance(kwargs.get("csv_sources"), list):
        register_csv_sources(kwargs["csv_sources"])
    locust_wrapper_proxy.get_user("sql_user").configure(user_detail_dict, **kwargs)
    return SqlUserWrapper


class SqlUserWrapper(User):
    """Locust user that issues SQL queries via SQLAlchemy."""

    host = "sqlite:///:memory:"
    wait_time = between(0.1, 0.2)

    def __init__(self, environment):
        super().__init__(environment)
        self._engine = None
        self._engine_url: Optional[str] = None

    def _ensure_engine(self, connection_string: Optional[str] = None):
        proxy_user = locust_wrapper_proxy.get_user("sql_user")
        url = connection_string or getattr(proxy_user, "connection_string", None) or self.host
        if self._engine is None or url != self._engine_url:
            try:
                from sqlalchemy import create_engine
            except ImportError as error:
                raise RuntimeError(
                    "SQLAlchemy is required for SqlUser; install with: pip install sqlalchemy"
                ) from error
            if self._engine is not None:
                self._engine.dispose()
            self._engine, self._engine_url = create_engine(url, future=True), url
        return self._engine

    def _fire(self, name: str, start: float, length: int, exception: Exception = None) -> None:
        self.environment.events.request.fire(
            request_type="SQL",
            name=name,
            response_time=(time.monotonic() - start) * 1000,
            response_length=length,
            exception=exception,
            context={},
            url=name,
            response=None,
            start_time=request_start_epoch(start),
        )

    def _execute(self, step: Dict[str, Any]) -> int:
        engine = self._ensure_engine(step.get("connection_string"))  # first: names a missing SQLAlchemy clearly
        from sqlalchemy import text
        with engine.connect() as connection:
            result = connection.execute(text(step["sql"]), step.get("params") or {})
            rows = len(result.fetchall()) if result.returns_rows else max(result.rowcount, 0)
            if step.get("commit"):
                connection.commit()
            return rows

    def _do_step(self, raw_task: Dict[str, Any]) -> None:
        step = with_connection_defaults("sql_user", parameter_resolver.resolve(raw_task))
        if not step.get("sql"):
            return
        name = step.get("name") or "sql"
        expect_rows = step.get("expect_rows")
        start = time.monotonic()
        try:
            rows = self._execute(step)
            if expect_rows is not None and int(rows) != int(expect_rows):
                raise AssertionError(f"expected {expect_rows} rows, got {rows}")
            self._fire(name, start, rows)
        except Exception as error:
            load_density_logger.debug(f"sql step failed: {error!r}")
            self._fire(name, start, 0, error)

    @task
    def run_tasks(self) -> None:
        run_template_tasks("sql_user", self._do_step)
