"""The load test window's content: settings on the left, the run and its result on the right."""

from collections.abc import Mapping
from typing import Any

from PySide6.QtCore import Qt, Slot
from PySide6.QtGui import QActionGroup, QKeySequence, QShortcut, QTextCursor
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMenu,
    QPlainTextEdit,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.load_density_gui_thread import LoadDensityGUIThread
from je_load_density.gui.preferences import Preferences
from je_load_density.gui.requests_panel import RequestsPanel
from je_load_density.gui.run_history_panel import RunHistoryPanel
from je_load_density.gui.settings_panel import SettingsPanel
from je_load_density.gui.stats_panel import StatsPanel
from je_load_density.gui.theme import THEMES, apply_theme, resolve_theme
from je_load_density.gui.timeline_panel import TimelinePanel

_ACTIVE = {"running", "stopping"}
_LOG_LINES = 500


class LoadDensityWidget(QWidget):
    """Configure one run, watch it and read its result; usable alone or inside another window.

    ``default_theme`` applies until the user picks a theme in the display menu.
    """

    def __init__(self, parent: QWidget | None = None, default_theme: str = "dark") -> None:
        super().__init__(parent)
        self._preferences = Preferences()
        if language := self._preferences.language():
            language_wrapper.reset_language(language)
        self.run_state = "idle"
        self.run_load_density_thread: LoadDensityGUIThread | None = None
        self.last_summary: Mapping[str, Any] = {}
        self._last_message = ""
        self.settings_panel = SettingsPanel()
        self.stats_panel = StatsPanel()
        self.timeline_panel = TimelinePanel()
        self.requests_panel = RequestsPanel()
        self.history_panel = RunHistoryPanel()
        self.log_panel = QPlainTextEdit()
        self.log_panel.setReadOnly(True)
        self.log_panel.setMaximumBlockCount(_LOG_LINES)
        self.log_panel.setFrameShape(QPlainTextEdit.NoFrame)
        self.start_button, self.stop_button = self.settings_panel.start_button, self.stats_panel.stop_button
        self._build_layout()
        self._build_display_menu(self._preferences.theme() or default_theme)
        self._connect()
        self.set_theme(self._preferences.theme() or default_theme)
        self.retranslate()
        self._set_state("idle")

    def _build_layout(self) -> None:
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        for panel in (self.timeline_panel, self.requests_panel, self.log_panel, self.history_panel):
            self.tabs.addTab(panel, "")
        self.display_button = QToolButton()
        self.display_button.setPopupMode(QToolButton.InstantPopup)
        self.tabs.setCornerWidget(self.display_button)
        run = QWidget()
        layout = QVBoxLayout(run)
        layout.setContentsMargins(12, 0, 16, 16)
        layout.setSpacing(8)
        layout.addWidget(self.stats_panel)
        layout.addWidget(self.tabs, 1)
        splitter = QSplitter()
        splitter.addWidget(self.settings_panel)
        splitter.addWidget(run)
        splitter.setChildrenCollapsible(False)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([320, 880])
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(splitter)

    def _build_display_menu(self, theme: str) -> None:
        self._display_menu = QMenu(self)
        self.display_button.setMenu(self._display_menu)
        self._language_heading = self._display_menu.addAction("")
        self._language_heading.setEnabled(False)
        languages = QActionGroup(self)
        for name, words in language_wrapper.choose_language_dict.items():
            action = languages.addAction(words["language_name"])
            action.setCheckable(True)
            action.setData(name)
            action.setChecked(name == language_wrapper.language)
            self._display_menu.addAction(action)
        languages.triggered.connect(self._pick_language)
        self._display_menu.addSeparator()
        self._theme_heading = self._display_menu.addAction("")
        self._theme_heading.setEnabled(False)
        self._themes = QActionGroup(self)
        for name in THEMES:
            action = self._themes.addAction("")
            action.setCheckable(True)
            action.setData(name)
            action.setChecked(name == theme)
            self._display_menu.addAction(action)
        self._themes.triggered.connect(self._pick_theme)

    def _connect(self) -> None:
        self.settings_panel.changed.connect(self._settings_changed)
        self.settings_panel.start_requested.connect(self.run_load_density)
        self.stop_button.clicked.connect(self.stop_load_density)
        for keys, action in (("F5", self.run_load_density), ("Shift+F5", self.stop_load_density)):
            shortcut = QShortcut(QKeySequence(keys), self)
            shortcut.setContext(Qt.WidgetWithChildrenShortcut)
            shortcut.activated.connect(action)

    def retranslate(self) -> None:
        """Show every text in the current language."""
        words = language_wrapper.language_word_dict
        for panel in (self.settings_panel, self.stats_panel, self.timeline_panel, self.requests_panel,
                      self.history_panel):
            panel.retranslate()
        for index, key in enumerate(("tab_timeline", "tab_requests", "tab_log", "tab_history")):
            self.tabs.setTabText(index, words[key])
        self.log_panel.setPlaceholderText(words["log_empty"])
        self.display_button.setText(words["display"])
        self._language_heading.setText(words["language"])
        self._theme_heading.setText(words["theme"])
        for action in self._themes.actions():
            action.setText(words[f"theme_{action.data()}"])

    def set_theme(self, name: str) -> None:
        """Apply the colours of a theme: ``dark``, ``light`` or ``system``."""
        theme = resolve_theme(name)
        apply_theme(self, theme)
        self.timeline_panel.apply_theme(theme)
        self.requests_panel.apply_theme(theme)

    def _pick_language(self, action) -> None:
        self._preferences.set_language(action.data())
        language_wrapper.reset_language(action.data())
        self.retranslate()

    def _pick_theme(self, action) -> None:
        self._preferences.set_theme(action.data())
        self.set_theme(action.data())

    @Slot()
    def _settings_changed(self) -> None:
        self.timeline_panel.show_plan(self.settings_panel.settings())

    @Slot()
    def run_load_density(self) -> None:
        """Start the run unless one is active; the last result stays until the settings are valid."""
        worker = self.run_load_density_thread
        if self.run_state in _ACTIVE or (worker is not None and worker.isRunning()):
            return
        if not self.settings_panel.validate():
            return
        settings = self.settings_panel.settings()
        worker = LoadDensityGUIThread(**settings.worker_arguments())
        self.run_load_density_thread = worker
        worker.state_changed.connect(self._worker_state)
        worker.snapshot_ready.connect(self._snapshot)
        worker.log_message.connect(self._append_log)
        worker.completed.connect(self._completed)
        self.log_panel.clear()
        self.last_summary, self._last_message = {}, ""
        self.stats_panel.set_snapshot({})
        self.stats_panel.set_message(language_wrapper.language_word_dict["starting"])
        self.requests_panel.set_records([])
        self.timeline_panel.begin(settings)
        self.tabs.setCurrentWidget(self.timeline_panel)
        self._set_state("running")
        worker.start()

    @Slot()
    def stop_load_density(self) -> None:
        """Show stopping at once and ask the isolated engine to cancel cooperatively."""
        if self.run_state != "running":
            return
        self._set_state("stopping")
        self.run_load_density_thread.request_stop()

    def _set_state(self, state: str) -> None:
        self.run_state = state
        self.stats_panel.set_state(state)
        self.settings_panel.setEnabled(state not in _ACTIVE)

    @Slot(str)
    def _worker_state(self, state: str) -> None:
        if self.run_state != "stopping":
            self._set_state(state)

    @Slot(dict)
    def _snapshot(self, snapshot: dict) -> None:
        self.last_summary = snapshot["summary"]
        if snapshot.get("run"):
            self.stats_panel.set_message("")
        self.stats_panel.set_snapshot(self.last_summary, snapshot.get("run"))
        self.requests_panel.set_records(snapshot.get("records", []))
        self.timeline_panel.add_snapshot(snapshot)

    @Slot(dict)
    def _completed(self, result: dict) -> None:
        self.last_summary = result.get("summary", self.last_summary)
        state = result["state"]
        self._set_state(state)
        text, problem = self._verdict(state)
        self.stats_panel.set_message(text, problem=problem)
        self._append_log(language_wrapper.language_word_dict[state])

    def _verdict(self, state: str) -> tuple[str, bool]:
        """Say what the end means and what to do about it."""
        words = language_wrapper.language_word_dict
        requests, failures = self.last_summary.get("requests", 0), self.last_summary.get("failures", 0)
        if state == "failed":
            return self._last_message or words["failed_without_reason"], True
        if not requests:
            return words["no_requests"], state == "completed"
        if failures == requests:
            return words["all_failed"], True
        return words["verdict"].format(requests=f"{requests:,}", failures=f"{failures:,}"), False

    @Slot(str)
    def _append_log(self, message: str) -> None:
        """Add a line, and keep the view where the reader scrolled to."""
        self._last_message = str(message)[:1200]
        bar = self.log_panel.verticalScrollBar()
        at_end = bar.value() == bar.maximum()
        self.log_panel.appendPlainText(self._last_message)
        if at_end:
            self.log_panel.moveCursor(QTextCursor.End)

    def shutdown(self) -> bool:
        """Cancel and join the worker before the widget is destroyed."""
        return self.run_load_density_thread is None or self.run_load_density_thread.shutdown()

    def closeEvent(self, event) -> None:
        """Allow destruction only after the execution thread has joined."""
        if self.shutdown():
            event.accept()
        else:
            event.ignore()
