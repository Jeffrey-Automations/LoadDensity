"""Settings for building the manual with Sphinx: https://www.sphinx-doc.org/en/master/usage/configuration.html"""

import re
import sys
import tomllib
from pathlib import Path

from docutils import nodes

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

project = "LoadDensity"
author = "JE-Chen"
project_copyright = "2021, JE-Chen"
with (ROOT / "pyproject.toml").open("rb") as file:
    release = tomllib.load(file)["project"]["version"]

extensions = ["sphinx.ext.autodoc", "sphinx.ext.napoleon", "sphinxcontrib.mermaid"]
autodoc_typehints_format = "short"
# Locust patches the standard library when it is imported, which Sphinx does not need.
autodoc_mock_imports = ["locust", "gevent"]

html_theme = "sphinx_rtd_theme"
html_static_path = ["_static"]
html_css_files = ["manual.css"]
html_theme_options = {"navigation_depth": 2}
# The HTML theme is always light, also for readers whose system is dark.
mermaid_light_theme = mermaid_dark_theme = "neutral"
mermaid_height = "auto"

_CHINESE_LINE_BREAK = re.compile(r"(?<=[\u3000-\u9fff\uff00-\uffef])\n(?=[\u3000-\u9fff\uff00-\uffef])")


def _join_chinese_lines(_app, doctree):
    """Drop line breaks inside Chinese sentences, which browsers would show as spaces."""
    broken = [text for text in doctree.findall(nodes.Text)
              if _CHINESE_LINE_BREAK.search(text) and not isinstance(text.parent, nodes.FixedTextElement)]
    for text in broken:
        text.parent.replace(text, nodes.Text(_CHINESE_LINE_BREAK.sub("", text)))


def setup(app):
    app.connect("doctree-read", _join_chinese_lines)
