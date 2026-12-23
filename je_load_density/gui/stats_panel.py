"""What the run is doing now: its state, where it runs, and the figures to judge it by."""

from collections.abc import Mapping
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.plot import clock, short_number
from je_load_density.gui.theme import set_role

STATE_MARKS = {"idle": "○", "running": "●", "stopping": "●", "completed": "✓", "failed": "✕", "cancelled": "■"}
_STATE_TONES = {"running": "busy", "stopping": "busy", "completed": "good", "failed": "bad"}
_FIGURES = ("running_users", "requests", "requests_per_second", "failed", "p50", "p95", "p99")
_ENGINE_NAMES = {"locust": "Locust"}
_NARROW = 640


class StatsPanel(QWidget):
    """Render run snapshots; it holds no state of its own beyond what it shows."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._state, self._summary, self._run = "idle", {}, None
        self.state_label, self.elapsed_label, self.run_label = QLabel(), QLabel(), QLabel()
        self.message_label = QLabel()
        for label in (self.run_label, self.message_label):
            # Host names and reasons come from the test, so they must not be read as markup.
            label.setTextFormat(Qt.PlainText)
            label.setWordWrap(True)
        set_role(self.state_label, "role", "heading")
        set_role(self.run_label, "role", "muted")
        self.stop_button = QPushButton()
        set_role(self.stop_button, "role", "stop")
        top = QHBoxLayout()
        top.setSpacing(16)
        top.addWidget(self.state_label)
        top.addWidget(self.elapsed_label)
        self.run_label.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        top.addWidget(self.run_label, 1)
        top.addWidget(self.stop_button)
        self._grid = QGridLayout()
        self._grid.setHorizontalSpacing(20)
        self._grid.setVerticalSpacing(1)
        self.figures = {name: (QLabel(), QLabel()) for name in _FIGURES}
        for caption, value in self.figures.values():
            set_role(caption, "role", "muted")
            set_role(value, "role", "figure")
        self._columns = 0
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 12, 0, 8)
        layout.setSpacing(8)
        layout.addLayout(top)
        layout.addWidget(self.message_label)
        layout.addLayout(self._grid)
        self._arrange(len(_FIGURES))
        self.set_message("")
        self.retranslate()

    def _arrange(self, columns: int) -> None:
        if columns == self._columns:
            return
        self._columns = columns
        for index, (caption, value) in enumerate(self.figures.values()):
            row, column = divmod(index, columns)
            self._grid.addWidget(caption, row * 2, column)
            self._grid.addWidget(value, row * 2 + 1, column)
        for column in range(len(_FIGURES)):
            self._grid.setColumnStretch(column, 1 if column < columns else 0)

    def resizeEvent(self, event) -> None:
        """Break the figures into two rows where one would cut them off."""
        self._arrange(4 if event.size().width() < _NARROW else len(_FIGURES))
        super().resizeEvent(event)

    def retranslate(self) -> None:
        """Show every text in the current language."""
        words = language_wrapper.language_word_dict
        self.stop_button.setText(words["stop"])
        self.stop_button.setToolTip("Shift+F5")
        for name, (caption, _value) in self.figures.items():
            caption.setText(words.get(name, f"{name} (ms)"))
        self.set_state(self._state)
        self.set_snapshot(self._summary, self._run)

    def set_state(self, state: str) -> None:
        """Name the state with a mark and a word; the colour only repeats it."""
        self._state = state
        self.state_label.setText(f"{STATE_MARKS[state]}  {language_wrapper.language_word_dict[state]}")
        set_role(self.state_label, "tone", _STATE_TONES.get(state, ""))
        self.stop_button.setVisible(state in {"running", "stopping"})
        self.stop_button.setEnabled(state == "running")

    def set_message(self, text: str, *, problem: bool = False) -> None:
        """Say what the result means or what to do next; an empty text takes the line away."""
        self.message_label.setText(text)
        self.message_label.setVisible(bool(text))
        set_role(self.message_label, "role", "problem" if problem else "")

    def set_snapshot(self, summary: Mapping[str, Any], run: Mapping[str, Any] | None = None) -> None:
        """Show cumulative totals and, once a run is known, its engine, target, time and workers."""
        self._summary, self._run = summary, run
        users = f"{summary.get('users', 0):,}"
        if run:
            users = f"{run['users']:,} / {run['target_users']:,}"
        rate, failures = summary.get("failure_rate", 0), summary.get("failures", 0)
        shown = {"running_users": users, "requests": f"{summary.get('requests', 0):,}",
                 "requests_per_second": short_number(summary.get("rps", 0)),
                 "failed": f"✕ {rate:.1%}" if failures else "0%"}
        for name, (_caption, value) in self.figures.items():
            known = bool(summary.get("requests")) or bool(run)
            text = shown.get(name) or short_number(summary.get(f"{name}_ms"))
            value.setText(text if known else "–")
        caption, value = self.figures["failed"]
        set_role(value, "tone", "bad" if failures else "")
        caption.setToolTip(f"{failures:,}" if failures else "")
        self._show_run(run)

    def _show_run(self, run: Mapping[str, Any] | None) -> None:
        if not run:
            self.run_label.clear()
            self.elapsed_label.clear()
            return
        words = language_wrapper.language_word_dict
        elapsed = clock(run["elapsed_seconds"])
        planned = run["planned_seconds"]
        self.elapsed_label.setText(words["elapsed_of"].format(elapsed=elapsed, planned=clock(planned))
                                   if planned else elapsed)
        engine = _ENGINE_NAMES.get(run["engine"], run["engine"])
        if run["mode"] != "local":
            engine = f"{engine} ({run['mode']})"
        parts = [words["run_target"].format(target=run["target"], engine=engine) if run["target"] else engine]
        workers = list(run["workers"].values())
        if workers:
            ready = sum(state in ("ready", "running") for state in workers)
            parts.append(words["workers_ready"].format(ready=ready, all=len(workers)))
        self.run_label.setText(", ".join(filter(None, [*parts, run["reason"]])))
