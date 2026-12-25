"""The language of the desktop window."""

from je_load_density.gui.language_wrapper.english import english_word_dict
from je_load_density.gui.language_wrapper.japanese import japanese_word_dict
from je_load_density.gui.language_wrapper.korean import korean_word_dict
from je_load_density.gui.language_wrapper.simplified_chinese import (
    simplified_chinese_word_dict,
)
from je_load_density.gui.language_wrapper.traditional_chinese import (
    traditional_chinese_word_dict,
)
from je_load_density.utils.logging.loggin_instance import load_density_logger


class LanguageWrapper:
    """Hold the texts of the chosen language; an unknown language changes nothing."""

    def __init__(self) -> None:
        self.language = "English"
        self.choose_language_dict: dict[str, dict[str, str]] = {
            "English": english_word_dict,
            "Traditional_Chinese": traditional_chinese_word_dict,
            "Simplified_Chinese": simplified_chinese_word_dict,
            "Japanese": japanese_word_dict,
            "Korean": korean_word_dict,
        }
        self.language_word_dict = self.choose_language_dict[self.language]

    def reset_language(self, language: str) -> None:
        """Choose the language for texts read from now on; an open window follows on ``retranslate()``."""
        load_density_logger.info(f"LanguageWrapper reset_language language: {language}")
        if language in self.choose_language_dict:
            self.language = language
            self.language_word_dict = self.choose_language_dict[language]


language_wrapper = LanguageWrapper()
