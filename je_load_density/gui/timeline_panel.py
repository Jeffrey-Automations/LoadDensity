"""Users, response time and throughput on one time axis with one cursor."""

from collections.abc import Mapping
from typing import Any

from PySide6.QtCore import Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (
    QButtonGroup,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.plot import Plot, Series, clock
from je_load_density.gui.run_settings import RunSettings
from je_load_density.gui.theme import Theme, set_role
from je_load_density.gui.timeline import MAX_SECONDS, Timeline

RECENT_SECONDS = 120
_EMPTY_SECONDS = 60


class TimelinePanel(QWidget):
    """Show the planned load before the run, and what ran and how the target answered during it."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.timeline = Timeline()
        self._plan = RunSettings()
        self.users_plot, self.latency_plot = Plot(), Plot()
        self.rate_plot = Plot(shows_time=True)
        self._whole, self._recent, self._copy = QPushButton(), QPushButton(), QPushButton()
        self._range = QButtonGroup(self)
        for button in (self._whole, self._recent):
            button.setCheckable(True)
            self._range.addButton(button)
        self._whole.setChecked(True)
        self._range.buttonClicked.connect(self.refresh)
        self._copy.clicked.connect(self.copy_values)
        self._cursor_label = QLabel()
        set_role(self._cursor_label, "role", "muted")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.setSpacing(0)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        for widget in (self._whole, self._recent, self._cursor_label):
            bar.addWidget(widget)
        bar.addStretch(1)
        bar.addWidget(self._copy)
        layout.addLayout(bar)
        layout.addSpacing(8)
        for plot, share in ((self.users_plot, 3), (self.latency_plot, 5), (self.rate_plot, 4)):
            plot.pointed.connect(self.point_at)
            layout.addWidget(plot, share)
        self.retranslate()

    def retranslate(self) -> None:
        """Show every text in the current language."""
        words = language_wrapper.language_word_dict
        self.users_plot.title = words["users"]
        self.latency_plot.title = words["plot_latency"]
        self.rate_plot.title = words["plot_rate"]
        self._whole.setText(words["whole_run"])
        self._recent.setText(words["last_two_minutes"])
        self._copy.setText(words["copy_values"])
        self._copy.setToolTip(words["copy_values_hint"])
        self.refresh()

    def apply_theme(self, theme: Theme) -> None:
        for plot in (self.users_plot, self.latency_plot, self.rate_plot):
            plot.theme = theme
            plot.update()

    def show_plan(self, settings: RunSettings) -> None:
        """Preview the load of the settings; the values of a finished run stay until the next one starts."""
        if not self.timeline.rows():
            self._plan = settings
            self.refresh()

    def begin(self, settings: RunSettings) -> None:
        """Forget the last run and outline the load of the new one."""
        self.timeline, self._plan = Timeline(), settings
        self._whole.setChecked(True)
        self.point_at(None)

    def add_snapshot(self, snapshot: Mapping[str, Any]) -> None:
        self.timeline.add(snapshot)
        self.refresh()

    @Slot(object)
    def point_at(self, second: float | None) -> None:
        """Move the shared cursor and say which second it reads."""
        for plot in (self.users_plot, self.latency_plot, self.rate_plot):
            plot.set_cursor_second(second)
        words = language_wrapper.language_word_dict
        self._cursor_label.setText("" if second is None else words["values_at"].format(time=clock(second)))
        self.refresh()

    @Slot()
    def refresh(self, *_button: object) -> None:
        """Draw the current values."""
        words = language_wrapper.language_word_dict
        rows, users = self.timeline.rows(), self.timeline.users()
        plan = self._plan.planned_load()
        planned = self.timeline.planned_seconds or (plan[-1][0] if plan else 0)
        elapsed = self.timeline.elapsed
        long_run = max(planned, elapsed) > RECENT_SECONDS
        self._whole.setVisible(long_run)
        self._recent.setVisible(long_run)
        self._copy.setEnabled(bool(rows))
        last = max(planned, elapsed) or _EMPTY_SECONDS
        span = (0.0 if not rows else max(0.0, elapsed - MAX_SECONDS), last)
        if self._recent.isChecked() and long_run:
            span = (max(0.0, elapsed - RECENT_SECONDS), max(elapsed, RECENT_SECONDS))
        load = [Series(words["planned"], "muted", plan, dashed=True)] if plan else []
        if users:
            load.append(Series(words["running_users"], "load", users, fill=True))
        self.users_plot.show_series(load, span)
        self.latency_plot.message = "" if rows else words["timeline_empty"]
        self.latency_plot.show_series(self._latency(rows), span)
        rate = [Series(words["all_requests"], "answer", [(row.second, row.rps) for row in rows], fill=True)]
        if any(row.failed_rps for row in rows):
            rate.append(Series(words["failed_requests"], "bad", [(row.second, row.failed_rps) for row in rows]))
        self.rate_plot.show_series(rate if rows else [], span)

    @staticmethod
    def _latency(rows) -> list[Series]:
        if not rows:
            return []
        return [Series(name, name, [(row.second, getattr(row, f"{name}_ms")) for row in rows])
                for name in ("p50", "p95", "p99")]

    @Slot()
    def copy_values(self) -> None:
        """Put the values behind the charts on the clipboard, for a spreadsheet."""
        QGuiApplication.clipboard().setText(self.timeline.csv())
        self._cursor_label.setText(language_wrapper.language_word_dict["values_copied"])
