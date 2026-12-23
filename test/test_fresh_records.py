"""A run can start with an empty record store, so that its reports leave earlier runs out."""

import pytest

from je_load_density.engine import entrypoints
from je_load_density.utils.reliability.preflight import PreflightError
from je_load_density.utils.test_record.test_record_class import test_record_instance


@pytest.fixture
def earlier_run(monkeypatch):
    kept = []
    monkeypatch.setattr(entrypoints, "_start_native",
                        lambda *_arguments: kept.append(len(test_record_instance.error_record_list)) or {})
    test_record_instance.clear_records()
    test_record_instance.add({"name": "earlier", "response_time_ms": 1.0}, successful=False)
    yield kept
    test_record_instance.clear_records()


@pytest.mark.parametrize("options, expected", [({}, 1), ({"fresh_records": False}, 1), ({"fresh_records": True}, 0)])
def test_records_of_earlier_runs_are_dropped_only_on_request(earlier_run, options, expected):
    entrypoints.start_test({"user": "http_user"}, engine="asyncio", tasks=[], **options)
    assert earlier_run == [expected]


def test_a_run_that_does_not_start_keeps_the_records(earlier_run, monkeypatch):
    def refuse(*_arguments):
        raise PreflightError("down")

    monkeypatch.setattr(entrypoints, "_check_reachable", refuse)
    with pytest.raises(PreflightError):
        entrypoints.start_test({"user": "http_user"}, engine="asyncio", tasks=[], fresh_records=True)
    assert len(test_record_instance.error_record_list) == 1


def test_only_booleans_are_accepted():
    with pytest.raises(ValueError, match="fresh_records"):
        entrypoints.start_test({"user": "http_user"}, engine="asyncio", tasks=[], fresh_records="yes")
