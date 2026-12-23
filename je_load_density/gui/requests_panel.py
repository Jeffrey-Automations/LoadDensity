"""The newest requests, with the failed ones a click away."""

from typing import Any

from PySide6.QtCore import QAbstractTableModel, QModelIndex, Qt, Slot
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableView,
    QVBoxLayout,
    QWidget,
)

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.theme import DARK, Theme, set_role

_COLUMNS = ("started_at", "request", "latency", "result")
_RIGHT = {0, 2}


class RequestModel(QAbstractTableModel):
    """Bounded request rows, newest first."""

    def __init__(self) -> None:
        super().__init__()
        self.theme: Theme = DARK
        self._records: list[dict[str, Any]] = []
        self._shown: list[dict[str, Any]] = []
        self._only_failed = False
        self._first_second: float | None = None

    def replace(self, records: list[dict[str, Any]]) -> None:
        """Show the rows of the newest snapshot; times count from the first request seen."""
        known = [record["start_time"] for record in records if record.get("start_time") is not None]
        if not records:
            self._first_second = None
        elif self._first_second is None and known:
            self._first_second = min(known)
        self._records = records
        self._filter()

    def set_only_failed(self, only_failed: bool) -> None:
        self._only_failed = only_failed
        self._filter()

    def _filter(self) -> None:
        self.beginResetModel()
        self._shown = [record for record in reversed(self._records) if record.get("failed") or not self._only_failed]
        self.endResetModel()

    def rowCount(self, parent: QModelIndex | None = None) -> int:
        return 0 if parent is not None and parent.isValid() else len(self._shown)

    def columnCount(self, parent: QModelIndex | None = None) -> int:
        return 0 if parent is not None and parent.isValid() else len(_COLUMNS)

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = Qt.DisplayRole) -> object:
        if orientation != Qt.Horizontal:
            return None
        if role == Qt.TextAlignmentRole:
            return int((Qt.AlignRight if section in _RIGHT else Qt.AlignLeft) | Qt.AlignVCenter)
        return language_wrapper.language_word_dict[_COLUMNS[section]] if role == Qt.DisplayRole else None

    def data(self, index: QModelIndex, role: int = Qt.DisplayRole) -> object:
        record = self._shown[index.row()]
        if role == Qt.DisplayRole:
            return self._text(record, _COLUMNS[index.column()])
        if role == Qt.TextAlignmentRole:
            return int((Qt.AlignRight if index.column() in _RIGHT else Qt.AlignLeft) | Qt.AlignVCenter)
        if role == Qt.ForegroundRole and index.column() == 3 and record.get("failed"):
            return QColor(self.theme.bad)
        return record.get("name") if role == Qt.ToolTipRole and index.column() == 1 else None

    def _text(self, record: dict[str, Any], column: str) -> str:
        words = language_wrapper.language_word_dict
        if column == "request":
            return str(record.get("name") or "")
        if column == "latency":
            latency = record.get("response_time_ms")
            return "" if latency is None else f"{latency:,.1f}"
        if column == "started_at":
            started = record.get("start_time")
            return "" if started is None or self._first_second is None else f"{started - self._first_second:,.1f} s"
        outcome = f"✕ {words['failed']}" if record.get("failed") else f"✓ {words['succeeded']}"
        return f"{outcome} ({record['status']})" if record.get("status") else outcome


class RequestsPanel(QWidget):
    """A table of requests with one filter."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.model = RequestModel()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setShowGrid(False)
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(28)
        header = self.table.horizontalHeader()
        header.setHighlightSections(False)
        header.setSectionResizeMode(QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.only_failed = QPushButton()
        self.only_failed.setCheckable(True)
        self.only_failed.toggled.connect(self._filter)
        self._note = QLabel()
        set_role(self._note, "role", "muted")
        bar = QHBoxLayout()
        bar.addWidget(self.only_failed)
        bar.addStretch(1)
        bar.addWidget(self._note)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 8, 0, 0)
        layout.addLayout(bar)
        layout.addWidget(self.table)
        self.retranslate()

    def retranslate(self) -> None:
        """Show every text in the current language."""
        self.only_failed.setText(language_wrapper.language_word_dict["only_failed"])
        self.model.headerDataChanged.emit(Qt.Horizontal, 0, len(_COLUMNS) - 1)
        self._describe()

    def apply_theme(self, theme: Theme) -> None:
        self.model.theme = theme
        self.table.viewport().update()

    def set_records(self, records: list[dict[str, Any]]) -> None:
        self.model.replace(records)
        self._describe()

    @Slot(bool)
    def _filter(self, only_failed: bool) -> None:
        self.model.set_only_failed(only_failed)
        self._describe()

    def _describe(self) -> None:
        words, shown = language_wrapper.language_word_dict, self.model.rowCount()
        empty = "no_failed_requests" if self.only_failed.isChecked() else "requests_empty"
        self._note.setText(words["newest_requests"].format(count=shown) if shown else words[empty])
