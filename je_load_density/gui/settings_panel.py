"""The form: what to test, how much load to apply, and the start button."""

import json
from pathlib import Path

from PySide6.QtCore import QPointF, Qt, Signal, Slot
from PySide6.QtGui import QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.plot import clock
from je_load_density.gui.run_settings import (
    HTTP_METHODS,
    RunSettings,
    action_file_problem,
    address_problem,
)
from je_load_density.gui.theme import set_role

_ENGINES = ("Locust", "asyncio")
_MAX_USERS, _MAX_SECONDS = 1_000_000, 7 * 24 * 3600


class NumberField(QSpinBox):
    """A whole number to type; the wheel changes it only when it has the focus."""

    def __init__(self, value: int, largest: int) -> None:
        super().__init__()
        self.setRange(1, largest)
        self.setValue(value)
        self.setButtonSymbols(QSpinBox.NoButtons)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccelerated(True)

    def wheelEvent(self, event) -> None:
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()


class ChoiceField(QComboBox):
    """A list to choose from. Its arrow is drawn here, because a style sheet can only take one from a file."""

    def paintEvent(self, event) -> None:
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(self.palette().color(QPalette.PlaceholderText), 1.6, Qt.SolidLine, Qt.RoundCap,
                            Qt.RoundJoin))
        middle = QPointF(self.width() - 15, self.height() / 2 + 2)
        painter.drawPolyline([middle + QPointF(-4, -4), middle, middle + QPointF(4, -4)])


def _label(role: str = "", buddy: QWidget | None = None) -> QLabel:
    label = QLabel()
    label.setWordWrap(buddy is None)
    if role:
        set_role(label, "role", role)
    if buddy is not None:
        label.setBuddy(buddy)
    return label


class SettingsPanel(QWidget):
    """Collect one :class:`RunSettings` and name each problem next to its field."""

    changed = Signal()
    start_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._build_fields()
        form = QWidget()
        layout = QVBoxLayout(form)
        layout.setContentsMargins(16, 12, 16, 8)
        layout.setSpacing(6)
        self._add_target(layout)
        layout.addSpacing(14)
        self._add_load(layout)
        layout.addSpacing(14)
        self._add_engine(layout)
        layout.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidget(form)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        outer.addWidget(scroll, 1)
        actions = QVBoxLayout()
        actions.setContentsMargins(16, 8, 16, 16)
        actions.setSpacing(8)
        actions.addWidget(self.save_button)
        actions.addWidget(self.start_button)
        outer.addLayout(actions)
        self.setMinimumWidth(290)
        self._connect()
        self.retranslate()

    def _build_fields(self) -> None:
        self.address_mode, self.file_mode = QPushButton(), QPushButton()
        self.modes = QButtonGroup(self)
        for button in (self.address_mode, self.file_mode):
            button.setCheckable(True)
            self.modes.addButton(button)
        self.address_mode.setChecked(True)
        self.url_input = QLineEdit("http://localhost:8080/")
        self.url_input.setPlaceholderText("https://")
        self.method_combobox = ChoiceField()
        self.method_combobox.addItems(HTTP_METHODS)
        self.action_file_input = QLineEdit()
        self.browse_button = QPushButton()
        self.user_count_input = NumberField(10, _MAX_USERS)
        self.spawn_rate_input = NumberField(2, _MAX_USERS)
        self.test_time_input = NumberField(30, _MAX_SECONDS)
        self.engine_combobox = ChoiceField()
        self.engine_combobox.addItems(_ENGINES)
        self.save_button, self.start_button = QPushButton(), QPushButton()
        set_role(self.start_button, "role", "start")

    def _add_target(self, layout: QVBoxLayout) -> None:
        self._target_heading = _label("heading")
        layout.addWidget(self._target_heading)
        modes = QHBoxLayout()
        modes.setSpacing(6)
        modes.addWidget(self.address_mode, 1)
        modes.addWidget(self.file_mode, 1)
        layout.addLayout(modes)
        self._address_box, address = QWidget(), QGridLayout()
        self._address_box.setLayout(address)
        self._method_label, self._address_label = _label(buddy=self.method_combobox), _label(buddy=self.url_input)
        self.address_problem = _label("problem")
        address.setContentsMargins(0, 4, 0, 0)
        address.setHorizontalSpacing(8)
        address.setVerticalSpacing(4)
        address.setColumnStretch(0, 1)
        address.setColumnStretch(1, 1)
        address.addWidget(self._address_label, 0, 0)
        address.addWidget(self.url_input, 1, 0, 1, 2)
        address.addWidget(self.address_problem, 2, 0, 1, 2)
        address.addWidget(self._method_label, 3, 0)
        address.addWidget(self.method_combobox, 4, 0)
        self._file_box, chosen = QWidget(), QGridLayout()
        self._file_box.setLayout(chosen)
        self._file_label, self.file_problem = _label(buddy=self.action_file_input), _label("problem")
        self._file_hint = _label("muted")
        chosen.setContentsMargins(0, 4, 0, 0)
        chosen.setVerticalSpacing(4)
        chosen.addWidget(self._file_label, 0, 0)
        chosen.addWidget(self.action_file_input, 1, 0)
        chosen.addWidget(self.browse_button, 1, 1)
        chosen.addWidget(self.file_problem, 2, 0, 1, 2)
        chosen.addWidget(self._file_hint, 3, 0, 1, 2)
        layout.addWidget(self._address_box)
        layout.addWidget(self._file_box)

    def _add_load(self, layout: QVBoxLayout) -> None:
        self._load_box, grid = QWidget(), QGridLayout()
        self._load_box.setLayout(grid)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 1)
        grid.setColumnStretch(1, 1)
        self._load_heading = _label("heading")
        self._users_label = _label(buddy=self.user_count_input)
        self._rate_label = _label(buddy=self.spawn_rate_input)
        self._duration_label = _label(buddy=self.test_time_input)
        self.load_hint = _label("muted")
        grid.addWidget(self._load_heading, 0, 0, 1, 2)
        grid.addWidget(self._users_label, 1, 0)
        grid.addWidget(self._rate_label, 1, 1)
        grid.addWidget(self.user_count_input, 2, 0)
        grid.addWidget(self.spawn_rate_input, 2, 1)
        grid.addWidget(self._duration_label, 3, 0, 1, 2)
        grid.addWidget(self.test_time_input, 4, 0, 1, 2)
        grid.addWidget(self.load_hint, 5, 0, 1, 2)
        layout.addWidget(self._load_box)

    def _add_engine(self, layout: QVBoxLayout) -> None:
        self._engine_label = _label("heading", buddy=self.engine_combobox)
        self._engine_hint = _label("muted")
        for widget in (self._engine_label, self.engine_combobox, self._engine_hint):
            layout.addWidget(widget)

    def _connect(self) -> None:
        self.modes.buttonClicked.connect(self._edited)
        self.browse_button.clicked.connect(self._browse)
        self.save_button.clicked.connect(self._save)
        self.start_button.clicked.connect(self.start_requested)
        for text in (self.url_input, self.action_file_input):
            text.textChanged.connect(self._edited)
            text.returnPressed.connect(self.start_requested)
            text.editingFinished.connect(self._leave_field)
        for number in (self.user_count_input, self.spawn_rate_input, self.test_time_input):
            number.valueChanged.connect(self._edited)
        for choice in (self.method_combobox, self.engine_combobox):
            choice.currentIndexChanged.connect(self._edited)

    def settings(self) -> RunSettings:
        """Return the current entries as they are, valid or not."""
        return RunSettings(
            address=self.url_input.text().strip(), method=self.method_combobox.currentText(),
            users=self.user_count_input.value(), spawn_rate=self.spawn_rate_input.value(),
            duration=self.test_time_input.value(), engine=self.engine_combobox.currentText().lower(),
            action_file=self.action_file_input.text().strip() if self.file_mode.isChecked() else "")

    def validate(self) -> bool:
        """Show the problem of the field in use and move there; return whether there is none."""
        problem = self._show_problem()
        if problem:
            field = self.action_file_input if self.file_mode.isChecked() else self.url_input
            field.setFocus(Qt.OtherFocusReason)
            field.selectAll()
        return not problem

    def _show_problem(self) -> str | None:
        words = language_wrapper.language_word_dict
        by_file = self.file_mode.isChecked()
        field, label = ((self.action_file_input, self.file_problem) if by_file
                        else (self.url_input, self.address_problem))
        problem = (action_file_problem if by_file else address_problem)(field.text().strip())
        label.setText(words[problem] if problem else "")
        label.setVisible(bool(problem))
        set_role(field, "invalid", "true" if problem else "false")
        return problem

    @Slot()
    def _leave_field(self) -> None:
        field = self.sender()
        if field.text().strip():
            self._show_problem()
        if not field.hasFocus():
            field.setCursorPosition(0)

    @Slot()
    def _edited(self, *_value: object) -> None:
        self._clear_problems()
        self._explain()
        self.changed.emit()

    def _clear_problems(self) -> None:
        for field, label in ((self.url_input, self.address_problem), (self.action_file_input, self.file_problem)):
            label.clear()
            label.hide()
            set_role(field, "invalid", "false")

    def _explain(self) -> None:
        """Say in a sentence what the numbers mean together."""
        words = language_wrapper.language_word_dict
        by_file = self.file_mode.isChecked()
        self._address_box.setVisible(not by_file)
        self._load_box.setVisible(not by_file)
        self._file_box.setVisible(by_file)
        self.save_button.setVisible(not by_file)
        load = self.settings()
        short = load.ramp_seconds > load.duration
        self.load_hint.setText(words["load_too_short" if short else "load_hint"].format(
            users=f"{load.users:,}", reached=f"{load.reached_users:,}", ramp=clock(load.ramp_seconds),
            hold=clock(load.duration - load.ramp_seconds), duration=clock(load.duration)))
        set_role(self.load_hint, "role", "warning" if short else "muted")
        self._engine_hint.setText(words[f"engine_{load.engine}_hint"])

    def retranslate(self) -> None:
        """Show every text in the current language."""
        words = language_wrapper.language_word_dict
        for widget, key in (
                (self._target_heading, "target"), (self.address_mode, "one_address"), (self.file_mode, "action_file"),
                (self._method_label, "method"), (self._address_label, "address"), (self._file_label, "file"),
                (self.browse_button, "browse"), (self._file_hint, "action_file_hint"), (self._load_heading, "load"),
                (self._users_label, "users"), (self._rate_label, "users_per_second"),
                (self._duration_label, "duration"), (self._engine_label, "engine"),
                (self.save_button, "save_action"), (self.start_button, "start")):
            widget.setText(words[key])
        self.start_button.setToolTip("F5")
        self._clear_problems()
        self._explain()

    @Slot()
    def _browse(self) -> None:
        words = language_wrapper.language_word_dict
        path, _filter = QFileDialog.getOpenFileName(self, words["action_file"], self.action_file_input.text(),
                                                    f"{words['action_file']} (*.json *.yaml *.yml)")
        if path:
            self.action_file_input.setText(path)

    @Slot()
    def _save(self) -> None:
        if not self.validate():
            return
        words = language_wrapper.language_word_dict
        path, _filter = QFileDialog.getSaveFileName(self, words["save_action"], "load_test.json", "JSON (*.json)")
        if path:
            self.save_actions(Path(path))

    def save_actions(self, path: Path) -> None:
        """Write the form as an action file and switch to it."""
        try:
            path.write_text(json.dumps(self.settings().as_actions(), indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
        except OSError:
            self.address_problem.setText(language_wrapper.language_word_dict["problem_save"])
            self.address_problem.show()
            return
        self.action_file_input.setText(str(path))
        self.file_mode.setChecked(True)
        self._edited()
