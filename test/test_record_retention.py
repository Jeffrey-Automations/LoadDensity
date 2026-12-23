"""Long runs keep bounded records while every request still counts."""

import json
import random
from types import SimpleNamespace

import pytest

from je_load_density.utils.dashboard import live_dashboard
from je_load_density.utils.generate_report.generate_summary_report import build_summary
from je_load_density.utils.test_record.run_statistics import LatencyHistogram
from je_load_density.utils.test_record.sqlite_persistence import list_runs, persist_records
from je_load_density.utils.test_record.test_record_class import TestRecord as RecordStore
from je_load_density.utils.test_record.test_record_class import configure_records, test_record_instance
from je_load_density.utils.test_record.window_statistics import recent_records
from je_load_density.wrapper.event.request_hook import request_hook


@pytest.fixture(autouse=True)
def default_store():
    test_record_instance.clear_records()
    yield
    configure_records()
    test_record_instance.clear_records()


def _entry(latency=10.0, name="home", start=100.0):
    return {"name": name, "response_time_ms": latency, "start_time": start}


def _respond(status=200, body="hello body", exception=None):
    response = SimpleNamespace(status_code=status, text=body, content=body.encode(), headers={"X-Id": "1"})
    request_hook(100.0, "http://local/", "GET", "home", {}, response, exception, len(body), 5.0)


@pytest.mark.parametrize("mode, success_text, failure_text", [
    ("none", None, None), ("failures", None, "hello body"), ("all", "hello body", "hello body"),
])
def test_response_bodies_follow_the_configured_mode(mode, success_text, failure_text):
    configure_records(response_bodies=mode)
    _respond()
    _respond(status=500, exception=ValueError("HTTP 500"))
    success, failure = test_record_instance.test_record_list[0], test_record_instance.error_record_list[0]
    assert success["text"] == success_text
    assert (success["content"] is None) == (success["headers"] is None) == (success_text is None)
    assert failure["text"] == failure_text
    assert (success["status_code"], success["response_length"]) == ("200", 10)


def test_long_bodies_are_cut():
    configure_records(response_bodies="all", max_body_chars=5)
    _respond()
    assert test_record_instance.test_record_list[0]["text"] == "hello"


@pytest.mark.parametrize("options", [
    {"response_bodies": "sometimes"}, {"max_records": 0}, {"max_records": True}, {"max_body_chars": -1},
])
def test_configure_records_rejects_invalid_settings(options):
    with pytest.raises(ValueError):
        configure_records(**options)


def test_dropped_records_stay_in_the_summary(tmp_path):
    configure_records(max_records=100)
    for index in range(1000):
        test_record_instance.add(_entry(latency=float(index)), successful=index % 10 != 0)
    assert len(test_record_instance.test_record_list) <= 110
    assert test_record_instance.test_record_list[-1]["response_time_ms"] == 999.0
    summary = build_summary()
    assert summary["totals"] == {"requests": 1000, "successes": 900, "failures": 100, "failure_rate": 0.1}
    assert summary["per_name"]["home"]["count"] == 900
    assert summary["latency_overall"]["p95_ms"] == pytest.approx(949, rel=0.011)
    database = str(tmp_path / "runs.db")
    persist_records(database, metadata={"build": "7"})
    metadata = json.loads(list_runs(database)[0]["metadata_json"])
    assert metadata == {"build": "7", "dropped_records": test_record_instance.dropped_records}


def test_live_summary_matches_the_exact_summary():
    rng = random.Random(7)
    for index in range(2000):
        test_record_instance.add(_entry(rng.lognormvariate(4, 1), name=f"n{index % 3}"), successful=index % 7 != 0)
    exact, live = build_summary(), test_record_instance.live_summary()
    assert live["totals"] == exact["totals"]
    assert live["latency_overall"] == pytest.approx(exact["latency_overall"], rel=0.02)
    for name, values in exact["per_name"].items():
        assert live["per_name"][name] == pytest.approx(values, rel=0.02)


def test_live_summary_follows_direct_changes_to_the_lists():
    store = RecordStore()
    store.test_record_list.extend([_entry(), _entry()])
    assert store.live_summary()["totals"]["requests"] == 2
    store.test_record_list.clear()
    store.error_record_list.append(_entry())
    assert store.live_summary()["totals"] == {"requests": 1, "successes": 0, "failures": 1, "failure_rate": 1.0}
    store.error_record_list[:] = [_entry(), _entry(), _entry()]
    assert store.live_summary()["totals"]["failures"] == 3
    store.replace_records([_entry(), _entry()], [])
    assert store.live_summary()["totals"]["failures"] == 0


def test_live_summary_reads_each_record_once(monkeypatch):
    store, counted = RecordStore(), []
    original = store._statistics.add
    monkeypatch.setattr(store._statistics, "add",
                        lambda record, successful: (counted.append(1), original(record, successful)))
    for _ in range(3):
        store.add(_entry(), successful=True)
        store.live_summary()
    assert len(counted) == 3


@pytest.mark.parametrize("values", [[0.0], [5.0], [1.0, 1000.0], [0.0, 0.0, 3.0]])
def test_histogram_percentiles_stay_within_the_measured_range(values):
    histogram = LatencyHistogram()
    for value in values:
        histogram.add(value)
    assert min(values) <= histogram.percentile(50) <= max(values)
    assert histogram.percentile(100) == pytest.approx(max(values), rel=0.011)


def test_recent_records_stops_at_old_ones():
    class Counting(list):
        read = 0

        def __getitem__(self, item):
            return Counting(super().__getitem__(item)) if isinstance(item, slice) else super().__getitem__(item)

        def __reversed__(self):
            for record in super().__reversed__():
                Counting.read += 1
                yield record

    records = Counting(_entry(start=float(second)) for second in range(1000))
    recent = recent_records(records, since=990.0)
    assert sorted(record["start_time"] for record in recent) == [float(second) for second in range(990, 1000)]
    assert Counting.read < 30


def test_recent_records_keeps_long_requests_and_skips_untimed_ones():
    records = [_entry(start=50.0, latency=60_000.0), {"name": "untimed"}, _entry(start=100.0)]
    assert [record["start_time"] for record in recent_records(records, since=45.0)] == [100.0, 50.0]


def test_dashboard_snapshot_covers_dropped_records(monkeypatch):
    monkeypatch.setattr(live_dashboard.time, "time", lambda: 1000.0)
    configure_records(max_records=10)
    for index in range(100):
        test_record_instance.add(_entry(start=900.0 + index), successful=True)
    snapshot = live_dashboard.snapshot_metrics(window_seconds=5)
    assert snapshot["totals"]["requests"] == 100
    assert snapshot["rps"] == 1.0


def test_events_with_only_the_arguments_of_locust_are_recorded():
    test_record_instance.clear_records()
    request_hook(request_type="PING", name="ping", response_time=1.5, response_length=0, exception=None, context={})
    (record,) = test_record_instance.test_record_list
    test_record_instance.clear_records()
    assert (record["name"], record["test_url"], record["start_time"]) == ("ping", "ping", None)
