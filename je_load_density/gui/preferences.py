"""The language and the theme the user picked, kept between starts."""

from PySide6.QtCore import QSettings

_LANGUAGE, _THEME = "language", "theme"


class Preferences:
    """Read and write the choices of the display menu; nothing about targets or runs is stored."""

    def __init__(self) -> None:
        self._store = QSettings(QSettings.IniFormat, QSettings.UserScope, "Integration-Automation", "LoadDensity")

    def language(self) -> str | None:
        """Return the picked language, or ``None`` when the user has not picked one."""
        return self._store.value(_LANGUAGE, None, type=str) or None

    def theme(self) -> str | None:
        """Return the picked theme, or ``None`` when the user has not picked one."""
        return self._store.value(_THEME, None, type=str) or None

    def set_language(self, language: str) -> None:
        self._store.setValue(_LANGUAGE, language)

    def set_theme(self, theme: str) -> None:
        self._store.setValue(_THEME, theme)
