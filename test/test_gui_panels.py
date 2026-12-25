"""The desktop window explains its settings, its result and its saved runs, in every language."""

import json
import os
import re
from pathlib import Path

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
pytest.importorskip("PySide6.QtWidgets")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import je_load_density.gui as gui_package  # noqa: E402
from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper  # noqa: E402
from je_load_density.gui.main_widget import LoadDensityWidget  # noqa: E402
from je_load_density.gui.requests_panel import RequestsPanel  # noqa: E402
from je_load_density.gui.run_history_panel import RunHistoryPanel, run_rows  # noqa: E402
from je_load_density.gui.run_settings import RunSettings, action_file_problem, address_problem  # noqa: E402
from je_load_density.gui.settings_panel import SettingsPanel  # noqa: E402
from je_load_density.gui.stats_panel import StatsPanel  # noqa: E402
from je_load_density.gui.theme import DARK, LIGHT  # noqa: E402

LANGUAGES = language_wrapper.choose_language_dict
_PLACEHOLDER = re.compile(r"{(\w+)}")


@pytest.fixture(autouse=True)
def private_preferences(tmp_path):
    """Keep the language and theme of whoever runs the tests out of them, and the other way round."""
    QApplication.instance() or QApplication([])
    QSettings.setPath(QSettings.IniFormat, QSettings.UserScope, str(tmp_path))
    language_wrapper.reset_language("English")
    yield
    language_wrapper.reset_language("English")


@pytest.mark.parametrize("language", LANGUAGES)
def test_every_language_has_every_text_with_the_same_placeholders(language):
    english, words = LANGUAGES["English"], LANGUAGES[language]
    assert set(words) == set(english)
    for key, text in english.items():
        assert words[key].strip(), key
        assert set(_PLACEHOLDER.findall(words[key])) == set(_PLACEHOLDER.findall(text)), key


def test_every_text_is_used_and_every_used_text_exists():
    folder = Path(gui_package.__path__[0])
    source = "\n".join(path.read_text(encoding="utf-8") for path in folder.glob("*.py"))
    known = set(LANGUAGES["English"])
    built = {f"theme_{name}" for name in ("dark", "light", "system")} | {"engine_locust_hint", "engine_asyncio_hint"}
    assert {key for key in known - built if not re.search(f"['\"]{key}['\"]", source)} == set()
    assert set(re.findall(r"words\[['\"](\w+)['\"]\]", source)) <= known


@pytest.mark.parametrize("address, problem", [
    ("http://localhost:8080/", None), ("https://example.com", None), ("", "problem_address_missing"),
    ("localhost:8080", "problem_address_form"), ("ftp://example.com", "problem_address_form"),
    ("http://", "problem_address_form"), ("http://host:99999/", "problem_address_form")])
def test_address_problems_are_named(address, problem):
    assert address_problem(address) == problem


def test_action_file_problems_are_named(tmp_path):
    (tmp_path / "run.json").write_text("{}", encoding="utf-8")
    (tmp_path / "run.txt").write_text("", encoding="utf-8")
    assert action_file_problem("") == "problem_file_missing"
    assert action_file_problem(str(tmp_path / "gone.json")) == "problem_file_not_found"
    assert action_file_problem(str(tmp_path / "run.txt")) == "problem_file_type"
    assert action_file_problem(str(tmp_path / "run.json")) is None


def test_problem_is_shown_at_its_field_and_goes_away_with_the_next_key():
    panel = SettingsPanel()
    panel.url_input.setText("localhost")
    assert not panel.validate()
    assert "https://" in panel.address_problem.text()
    assert panel.url_input.property("invalid") == "true"
    panel.url_input.setText("http://localhost")
    assert panel.address_problem.isHidden()
    assert panel.validate()


def test_load_is_explained_and_a_ramp_longer_than_the_test_is_a_warning():
    panel = SettingsPanel()
    for field, value in ((panel.user_count_input, 100), (panel.spawn_rate_input, 5), (panel.test_time_input, 60)):
        field.setValue(value)
    assert panel.load_hint.text() == "All 100 users are running after 0:20, then 0:40 at full load."
    panel.test_time_input.setValue(10)
    assert panel.load_hint.text().startswith("Only 50 of 100 users start within 0:10.")
    assert panel.load_hint.property("role") == "warning"


def test_action_file_hides_the_load_it_brings_itself(tmp_path):
    panel = SettingsPanel()
    panel.action_file_input.setText(str(tmp_path / "run.json"))
    assert panel.settings().action_file == ""
    panel.file_mode.click()
    assert panel._load_box.isHidden()
    assert panel.settings().action_file.endswith("run.json")
    assert panel.settings().planned_load() == []


def test_form_is_saved_as_an_action_file_that_the_command_line_runs(tmp_path, monkeypatch):
    from je_load_density.engine import entrypoints
    from je_load_density.utils.executor.action_executor import Executor

    panel = SettingsPanel()
    panel.url_input.setText("https://example.com/a")
    panel.method_combobox.setCurrentText("POST")
    panel.engine_combobox.setCurrentText("asyncio")
    path = tmp_path / "saved.json"
    panel.save_actions(path)
    assert panel.settings().action_file == str(path)
    calls = []
    executor = Executor()
    monkeypatch.setitem(executor.event_dict, "LD_start_test",
                        lambda user_detail_dict, **options: calls.append((user_detail_dict, options)))
    executor.execute_action(json.loads(path.read_text(encoding="utf-8")))
    assert calls == [({"user": "fast_http_user"}, {
        "user_count": 10, "spawn_rate": 2, "test_time": 30, "engine": "asyncio",
        "tasks": {"post": {"request_url": "https://example.com/a"}}})]
    assert set(calls[0][1]) - {"engine", "tasks"} <= set(entrypoints.start_test.__annotations__)


def test_saving_to_a_folder_that_is_gone_is_a_named_problem(tmp_path):
    panel = SettingsPanel()
    panel.save_actions(tmp_path / "gone" / "saved.json")
    assert "could not be written" in panel.address_problem.text()
    assert panel.address_mode.isChecked()


def test_picked_language_and_theme_apply_at_once_and_after_a_restart():
    widget = LoadDensityWidget()
    entries = {action.data(): action for action in widget._display_menu.actions() if action.data()}
    entries["Traditional_Chinese"].trigger()
    entries["light"].trigger()
    assert widget.start_button.text() == "開始測試"
    assert widget.tabs.tabText(0) == "時間軸"
    assert widget.timeline_panel.users_plot.theme is LIGHT
    widget.close()
    language_wrapper.reset_language("English")
    again = LoadDensityWidget()
    assert again.start_button.text() == "開始測試"
    assert again.timeline_panel.users_plot.theme is LIGHT
    again.close()


def test_embedded_widget_is_dark_until_a_theme_is_picked():
    widget = LoadDensityWidget()
    assert widget.timeline_panel.users_plot.theme is DARK
    widget.close()


def test_figures_break_into_two_rows_in_a_narrow_window():
    panel = StatsPanel()
    panel.resize(900, 120)
    panel.grab()
    assert panel._columns == 7
    panel.resize(500, 160)
    panel.grab()
    assert panel._columns == 4


def test_failures_are_marked_with_a_sign_and_not_only_a_colour():
    panel = StatsPanel()
    panel.set_snapshot({"requests": 1234567, "failures": 40, "failure_rate": 0.032, "rps": 12.3, "p95_ms": None})
    assert panel.figures["failed"][1].text() == "✕ 3.2%"
    assert panel.figures["requests"][1].text() == "1,234,567"
    assert panel.figures["p95"][1].text() == "–"


def test_requests_are_newest_first_and_can_be_limited_to_failed_ones():
    panel = RequestsPanel()
    panel.set_records([
        {"name": "first", "failed": False, "status": 200, "start_time": 5.0, "response_time_ms": 1234.5},
        {"name": "second", "failed": True, "status": 503, "start_time": 7.5, "response_time_ms": None}])

    def row(number):
        return [panel.model.index(number, column).data() for column in range(4)]

    assert row(0) == ["2.5 s", "second", "", "✕ Failed (503)"]
    assert row(1) == ["0.0 s", "first", "1,234.5", "✓ Succeeded (200)"]
    panel.only_failed.click()
    assert panel.model.rowCount() == 1
    panel.set_records([])
    assert panel._note.text() == "No failed requests"


def test_saved_runs_compare_with_the_run_before():
    runs = [{"started_at": "2026-12-01T10:00:00.123", "label": None, "requests": 1000, "failure_rate": 0.0,
             "p50_ms": 10.0, "p95_ms": 100.0, "p99_ms": 200.0},
            {"started_at": "2026-12-02T10:00:00", "label": "new", "requests": 1000, "failure_rate": 0.01,
             "p50_ms": 10.0, "p95_ms": 125.0, "p99_ms": 200.0}]
    assert run_rows(runs) == [
        ("2026-12-02 10:00:00", "new", "1,000", "1.0%", "10.0", "125.0", "200.0", "▲ 25%"),
        ("2026-12-01 10:00:00", "", "1,000", "0.0%", "10.0", "100.0", "200.0", "")]


def test_saved_runs_are_read_from_the_file_that_persist_records_wrote(tmp_path):
    from je_load_density.utils.test_record.sqlite_persistence import persist_records
    from je_load_density.utils.test_record.test_record_class import test_record_instance

    test_record_instance.clear_records()
    test_record_instance.test_record_list.append({"name": "r", "response_time_ms": 12.0, "status_code": 200})
    database = tmp_path / "runs.db"
    try:
        persist_records(str(database), label="nightly")
    finally:
        test_record_instance.clear_records()
    panel = RunHistoryPanel()
    assert "LD_persist_records" in panel.note.text()
    panel.show_database(str(database))
    assert panel.table.rowCount() == 1
    assert panel.table.item(0, 1).text() == "nightly"
    (tmp_path / "other.db").write_text("not a database", encoding="utf-8")
    panel.show_database(str(tmp_path / "other.db"))
    assert panel.table.rowCount() == 0
    assert "holds no saved runs" in panel.note.text()


def test_ramp_is_limited_to_the_duration():
    assert RunSettings(users=10, spawn_rate=1, duration=4).planned_load() == [(0, 0), (4, 4), (4, 4), (4, 0)]
