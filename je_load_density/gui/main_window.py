"""The desktop window, started with ``python -m je_load_density.gui``."""

import sys

from PySide6.QtWidgets import QApplication, QMainWindow, QWidget

from je_load_density.gui.language_wrapper.multi_language_wrapper import language_wrapper
from je_load_density.gui.main_widget import LoadDensityWidget
from je_load_density.gui.theme import name_windows_taskbar_entry


class LoadDensityUI(QMainWindow):
    """Host the load test widget as a window of its own, in the desktop's light or dark theme."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        name = language_wrapper.language_word_dict["application_name"]
        name_windows_taskbar_entry(name)
        self.load_density_widget = LoadDensityWidget(default_theme="system")
        self.setCentralWidget(self.load_density_widget)
        self.setWindowTitle(name)
        self.setMinimumSize(820, 640)
        self.resize(1240, 860)

    def closeEvent(self, event) -> None:
        """Cancel and join the child supervisor before destroying the main window."""
        if self.load_density_widget.shutdown():
            event.accept()
        else:
            event.ignore()


def main() -> int:
    """Open the window and run until it is closed."""
    application = QApplication.instance() or QApplication(sys.argv)
    window = LoadDensityUI()
    window.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
