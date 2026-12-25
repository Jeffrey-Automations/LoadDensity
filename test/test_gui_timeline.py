"""The charts of the desktop window show what the snapshots carry: planned load, users, latency and rate."""

import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QEvent, Qt  # noqa: E402
from PySide6.QtGui import QGuiApplication, QKeyEvent  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from je_load_density.gui.plot import Series, clock, nice_step, short_number, time_step  # noqa: E402
from je_load_density.gui.run_protocol import make_snapshot  # noqa: E402
from je_load_density.gui.run_settings import RunSettings  # noqa: E402
from je_load_density.gui.timeline import MAX_SECONDS, Timeline  # noqa: E402
from je_load_density.gui.timeline_panel import TimelinePanel  # noqa: E402

START = 1000.0


def _run(elapsed, users=2, planned=10.0):
    return {"engine": "asyncio", "mode": "local", "state": "running", "target": "http://h", "users": users,
            "target_users": 2, "elapsed_seconds": elapsed, "planned_seconds": planned, "workers": {},
            "health": None, "reason": None}


def _snapshot(success, failures, elapsed, **run):
    return make_snapshot(success, failures, start_time=START, end_time=START + elapsed, run=_run(elapsed, **run))


def _record(second, latency):
    return {"name": "r", "start_time": START + second, "response_time_ms": latency}


@pytest.fixture
def panel():
    application = QApplication.instance() or QApplication([])
    widget = TimelinePanel()
    yield widget
    widget.close()
    widget.deleteLater()
    application.processEvents()


def test_latency_counts_failed_requests_and_leaves_gaps_open(panel):
    panel.add_snapshot(_snapshot([_record(0.1, 10), _record(0.2, 30)], [_record(2.1, 80)], 3))
    p50, _p95, p99 = panel.latency_plot.series
    assert [segment[0][1] for segment in p50.segments()] == [10, 80]
    assert [segment[0][1] for segment in p99.segments()] == [30, 80]
    everything, failed = panel.rate_plot.series
    assert [value for _second, value in everything.points] == [2, 0, 1]
    assert [value for _second, value in failed.points] == [0, 0, 1]


def test_plan_is_outlined_before_the_run_and_kept_beside_the_users_that_ran(panel):
    panel.show_plan(RunSettings(users=4, spawn_rate=2, duration=10))
    assert panel.users_plot.series[0].points == [(0, 0), (2, 4), (10, 4), (10, 0)]
    assert panel.latency_plot.message
    panel.begin(RunSettings(users=4, spawn_rate=2, duration=10))
    panel.add_snapshot(_snapshot([_record(0.1, 10)], [], 1, users=3))
    planned, running = panel.users_plot.series
    assert planned.dashed
    assert running.points[-1] == (1.0, 3.0)
    assert panel.users_plot.span == (0.0, 10.0)
    assert not panel.latency_plot.message


def test_editing_the_settings_keeps_the_values_of_a_finished_run(panel):
    panel.add_snapshot(_snapshot([_record(0.1, 10)], [], 1))
    panel.show_plan(RunSettings(users=999))
    assert panel.timeline.rows()
    assert max(value for _second, value in panel.users_plot.series[0].points) != 999


def test_seconds_of_older_snapshots_stay_and_open_ones_are_replaced():
    timeline = Timeline()
    timeline.add(_snapshot([_record(0.1, 10)], [], 1.6))
    older = _snapshot([_record(1.7, 40)], [], 3)
    older["windows"] = older["windows"][1:]
    timeline.add(older)
    assert [(row.second, row.p50_ms) for row in timeline.rows()] == [(0.5, 10), (1.5, 40), (2.5, None)]


def test_second_in_progress_is_left_out_because_its_rate_is_not_known():
    timeline = Timeline()
    timeline.add(_snapshot([_record(0.1, 10), _record(1.05, 10)], [], 1.1))
    assert [row.rps for row in timeline.rows()] == [1]


def test_nothing_is_drawn_before_the_engine_reports_a_run():
    timeline = Timeline()
    timeline.add(make_snapshot([], [], start_time=START, end_time=START + 5))
    assert timeline.rows() == []
    assert timeline.elapsed == 0


def test_timeline_keeps_the_newest_hour():
    timeline = Timeline()
    window = {"duration_seconds": 1.0, "rps": 1.0, "p50_ms": 1.0, "p95_ms": 1.0, "p99_ms": 1.0}
    timeline.add({"run": _run(5000, planned=None), "time": START + 5000,
                  "windows": [{**window, "start_time": START + second} for second in range(5000)]})
    rows = timeline.rows()
    assert len(rows) == MAX_SECONDS
    assert rows[-1].second == 4999.5


def test_long_run_offers_the_last_two_minutes(panel):
    assert panel._recent.isHidden()
    panel.add_snapshot(_snapshot([_record(299, 10)], [], 300, planned=600.0))
    assert not panel._recent.isHidden()
    assert panel.rate_plot.span == (0.0, 600.0)
    panel._recent.click()
    assert panel.rate_plot.span == (180.0, 300.0)


def test_one_cursor_reads_all_plots_and_arrow_keys_move_it(panel):
    panel.add_snapshot(_snapshot([_record(0.1, 10), _record(1.1, 20), _record(2.1, 30)], [], 3))
    right, escape = (QKeyEvent(QEvent.KeyPress, key, Qt.NoModifier) for key in (Qt.Key_Right, Qt.Key_Escape))
    panel.latency_plot.keyPressEvent(right)
    assert panel.rate_plot.cursor_second == 2.5
    panel.latency_plot.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Left, Qt.NoModifier))
    assert [value for _line, value in panel.latency_plot.legend()] == ["20", "20", "20"]
    assert "p50 20" in panel.latency_plot.accessibleDescription()
    assert "0:02" in panel._cursor_label.text()
    panel.latency_plot.keyPressEvent(escape)
    assert panel.users_plot.cursor_second is None


def test_values_are_copied_as_one_csv_row_per_second(panel):
    panel.add_snapshot(_snapshot([_record(0.1, 10)], [], 1))
    panel.copy_values()
    header, first = QGuiApplication.clipboard().text().splitlines()
    assert header.startswith("second,users,requests_per_second,failed_per_second,p50_ms")
    assert first == "0.500,,1.000,0.000,10.000,10.000,10.000"


def test_plots_paint_every_state(panel):
    panel.resize(700, 500)
    for snapshot in (None, _snapshot([_record(0.1, 10), _record(1.1, 20)], [_record(1.2, 20000)], 3)):
        if snapshot:
            panel.add_snapshot(snapshot)
            panel.point_at(1.5)
        assert not panel.grab().isNull()


def test_outline_is_read_between_its_corners():
    outline = Series("Planned", "muted", [(0, 0), (4, 8), (10, 8), (10, 0)], dashed=True)
    assert outline.value_at(2) == 4
    assert outline.value_at(None) == 8
    assert outline.value_at(11) is None


@pytest.mark.parametrize("span, step", [(1.05, 0.5), (90, 50), (300, 100), (20000, 10000)])
def test_grid_steps_are_round(span, step):
    assert nice_step(span, 3) == pytest.approx(step)


def test_times_and_values_are_written_for_reading():
    assert [clock(value) for value in (0, 61, 3661)] == ["0:00", "1:01", "1:01:01"]
    assert [short_number(value) for value in (None, 0, 4.25, 1234, 15000, 2_500_000)] == [
        "–", "0", "4.2", "1,234", "15K", "2.5M"]
    assert [time_step(span, 8) for span in (10, 60, 3600, 100000)] == [2, 10, 600, 3600]
