"""Runs that ``LD_persist_records`` saved, side by side, to spot a regression."""

import sqlite3
from typing import Any

from PySide6.QtCore import Qt, Slot
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.theme import set_role
from je_load_density.utils.regression.multi_run_trend import trend_runs

RUN_LIMIT = 50
_COLUMNS = ("started_at", "label", "requests", "failed", "p50", "p95", "p99", "p95_change")
_TEXT_COLUMNS = {0, 1}


def _change(run: dict[str, Any], before: dict[str, Any] | None) -> str:
    """Compare p95 with the run before it, in words a reader sees at once: up is slower."""
    if before is None or not before["p95_ms"]:
        return ""
    change = run["p95_ms"] / before["p95_ms"] - 1
    if abs(change) < 0.005:
        return "0%"
    return f"{'▲' if change > 0 else '▼'} {abs(change):.0%}"


def run_rows(runs: list[dict[str, Any]]) -> list[tuple[str, ...]]:
    """Write saved runs as table rows, newest first."""
    rows = []
    for index, run in enumerate(runs):
        rows.append((str(run["started_at"] or "")[:19].replace("T", " "), str(run["label"] or ""),
                     f"{run['requests']:,}", f"{run['failure_rate']:.1%}",
                     *(f"{run[f'{name}_ms']:,.1f}" for name in ("p50", "p95", "p99")),
                     _change(run, runs[index - 1] if index else None)))
    return rows[::-1]


class RunHistoryPanel(QWidget):
    """Tabular view of the newest saved runs of one SQLite file."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._database: str | None = None
        self._problem = False
        self.table = QTableWidget(0, len(_COLUMNS))
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self._open_button, self._refresh_button, self.note = QPushButton(), QPushButton(), QLabel()
        self.note.setWordWrap(True)
        self.note.setTextFormat(Qt.PlainText)
        set_role(self.note, "role", "muted")
        self._open_button.clicked.connect(self._open)
        self._refresh_button.clicked.connect(self.refresh)
        bar = QHBoxLayout()
        bar.addWidget(self._open_button)
        bar.addWidget(self._refresh_button)
        bar.addWidget(self.note, 1)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.addLayout(bar)
        layout.addWidget(self.table)
        self.retranslate()

    def retranslate(self) -> None:
        """Show every text in the current language."""
        words = language_wrapper.language_word_dict
        self._open_button.setText(words["history_open"])
        self._refresh_button.setText(words["history_refresh"])
        for column, name in enumerate(_COLUMNS):
            item = QTableWidgetItem(words.get(name, f"{name} (ms)"))
            item.setTextAlignment((Qt.AlignLeft if column in _TEXT_COLUMNS else Qt.AlignRight) | Qt.AlignVCenter)
            self.table.setHorizontalHeaderItem(column, item)
        self._describe()

    def _describe(self) -> None:
        words = language_wrapper.language_word_dict
        self._refresh_button.setEnabled(self._database is not None)
        if self._problem:
            self.note.setText(words["history_problem"])
        elif self._database is None:
            self.note.setText(words["history_empty"])
        else:
            self.note.setText(self._database)
        set_role(self.note, "role", "problem" if self._problem else "muted")

    @Slot()
    def _open(self) -> None:
        words = language_wrapper.language_word_dict
        path, _filter = QFileDialog.getOpenFileName(self, words["history_open"], "",
                                                    "SQLite (*.db *.sqlite *.sqlite3)")
        if path:
            self.show_database(path)

    def show_database(self, path: str) -> None:
        """Read a database and remember it for the refresh button."""
        self._database = path
        self.refresh()

    @Slot()
    def refresh(self) -> None:
        """Read the runs again; a file without saved runs is named as the problem."""
        if self._database is None:
            return
        try:
            runs = trend_runs(self._database, limit=RUN_LIMIT)["per_run"]
            self._problem = False
        except sqlite3.Error:
            runs, self._problem = [], True
        rows = run_rows(runs)
        self.table.setRowCount(len(rows))
        for row, values in enumerate(rows):
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setTextAlignment((Qt.AlignLeft if column in _TEXT_COLUMNS else Qt.AlignRight) | Qt.AlignVCenter)
                self.table.setItem(row, column, item)
        self._describe()
