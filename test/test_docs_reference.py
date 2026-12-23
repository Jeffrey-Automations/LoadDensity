"""The manual and the READMEs match the code: generated pages, command names, imports and examples."""

import ast
import importlib.util
import inspect
import json
import re
import shlex
import sys
import textwrap
import unicodedata
from functools import cache
from pathlib import Path

import pytest

import je_load_density
from je_load_density.__main__ import _build_parser
from je_load_density.engine.arrivals import ArrivalPlan
from je_load_density.engine.async_config import _HTTP_FIELDS, validate_shape, validate_tasks
from je_load_density.engine.protocols import session_class
from je_load_density.utils.executor.action_executor import executor

ROOT = Path(__file__).resolve().parents[1]
MANUAL = ROOT / "docs" / "source"
CHAPTERS = sorted(path.relative_to(MANUAL / "En") for path in (MANUAL / "En").rglob("*.rst")
                  if path.name != "en_index.rst")
READMES = [ROOT / "README.md", *sorted((ROOT / "README").glob("*.md"))]
DOCUMENTS = [*sorted(MANUAL.rglob("*.rst")), *READMES]
_HTTP_USERS = {"http_user", "fast_http_user", "async_http_user"}
_RST_BLOCK = re.compile(r"^( *)\.\. code-block:: (\w+)\n((?:\1 +:.*\n)*)\n((?:\1 +.*\n|\n)+)", re.M)
_MARKDOWN_BLOCK = re.compile(r"^( *)```(\w+)\n(.*?)^\1```", re.M | re.S)


def _name(path):
    return path.relative_to(ROOT).as_posix()


@cache
def _reference():
    spec = importlib.util.spec_from_file_location("docs_reference", ROOT / "scripts" / "docs_reference.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def _blocks(path, *languages):
    """Return the code blocks of a document in one of ``languages``."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".md":
        found = [(match[2], match[3]) for match in _MARKDOWN_BLOCK.finditer(text)]
    else:
        found = [(match[2], match[4]) for match in _RST_BLOCK.finditer(text + "\n")]
    return [textwrap.dedent(code).strip() for language, code in found if language in languages]


def _defined_names(module):
    """Return what a module of the package defines or imports, read from its source: the window needs PySide6."""
    path = ROOT.joinpath(*module.split("."))
    path = path / "__init__.py" if path.is_dir() else path.with_suffix(".py")
    names = set()
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, (ast.ImportFrom, ast.Import)):
            names.update(alias.asname or alias.name for alias in node.names)
        elif isinstance(node, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            names.update(target.id for target in targets if isinstance(target, ast.Name))
    return names


def _actions(value):
    """Yield every command with its arguments in a JSON example."""
    if isinstance(value, dict):
        value = value.get("load_density", [])
    if value and isinstance(value[0], str) and value[0].startswith("LD_"):
        yield value[0], value[1] if len(value) > 1 else []
    else:
        for item in value:
            if isinstance(item, list):
                yield from _actions(item)


def _check_test(arguments):
    """Validate the tasks of an ``LD_start_test`` example, for every kind of user in it."""
    detail = arguments["user_detail_dict"]
    for entry in detail.get("users") or [detail]:
        tasks = entry.get("tasks", arguments.get("tasks"))
        validate_tasks(tasks, None if entry["user"] in _HTTP_USERS else session_class(entry["user"]).validate)


@pytest.mark.parametrize("path, content", [pytest.param(*page, id=_name(page[0])) for page in _reference().pages()])
def test_a_generated_page_is_up_to_date(path, content):
    assert path.read_text(encoding="utf-8") == content, "run: python scripts/docs_reference.py"


@pytest.mark.parametrize("path", DOCUMENTS, ids=_name)
def test_every_command_that_is_named_exists(path):
    text = path.read_text(encoding="utf-8")
    named = {name for name in re.findall(r"\bLD_[a-z]\w*", text) if not name.endswith("_")}  # LD_stop_... is a group
    added = set(re.findall(r'add_command_to_executor\(\{"(\w+)"', text))
    assert named - added <= set(executor.event_dict)


@pytest.mark.parametrize("path", DOCUMENTS, ids=_name)
def test_python_examples_compile_and_import_what_exists(path):
    for code in _blocks(path, "python"):
        for node in ast.walk(ast.parse(code)):
            if isinstance(node, ast.ImportFrom) and node.module.split(".")[0] == "je_load_density":
                wanted = {alias.name for alias in node.names}
                if node.module == "je_load_density":  # its names are loaded when they are used
                    assert {name for name in wanted if not hasattr(je_load_density, name)} == set()
                else:
                    assert wanted <= _defined_names(node.module)


@pytest.mark.parametrize("path", DOCUMENTS, ids=_name)
def test_json_examples_fit_the_commands(path):
    for code in _blocks(path, "json"):
        value = json.loads(code)
        for command, arguments in _actions(value):
            function = _reference()._implementation(executor.event_dict[command])
            if isinstance(arguments, dict):
                inspect.signature(function).bind(**arguments)
            else:
                inspect.signature(function).bind(*arguments)
            if command == "LD_start_test":
                _check_test(arguments)
        if isinstance(value, dict) and value.get("load_shape") == "arrival_rate":
            ArrivalPlan(value["shape_config"])
        elif isinstance(value, dict) and "load_shape" in value:
            validate_shape(value["load_shape"], value["shape_config"])


@pytest.mark.parametrize("path", DOCUMENTS, ids=_name)
def test_command_lines_have_the_options_they_use(path):
    for code in _blocks(path, "bash"):
        for line in code.replace("\\\n", " ").splitlines():
            words = shlex.split(line, comments=True)
            while words and re.match(r"\w+=", words[0]):
                words.pop(0)
            if words[:3] == ["python", "-m", "je_load_density"]:
                words = ["loaddensity", *words[3:]]
            if words[:1] == ["loaddensity"] and words[1:] != ["--help"]:
                _build_parser().parse_args(words[1:])


def test_both_languages_have_the_same_chapters():
    assert CHAPTERS == sorted(path.relative_to(MANUAL / "Zh") for path in (MANUAL / "Zh").rglob("*.rst")
                              if path.name != "zh_index.rst")


def _outline(path):
    """Return the underline character of every heading."""
    return re.findall(r"^\S.*\n([=~^-])\1{2,}$", path.read_text(encoding="utf-8"), re.M)


@pytest.mark.parametrize("chapter", CHAPTERS, ids=lambda chapter: chapter.stem)
def test_both_languages_have_the_same_sections_and_examples(chapter):
    english, chinese = MANUAL / "En" / chapter, MANUAL / "Zh" / chapter
    assert _outline(english) == _outline(chinese)
    languages = "python", "json", "bash", "yaml", "text"
    assert _blocks(english, *languages) == _blocks(chinese, *languages)


def test_the_readmes_have_the_same_sections_and_examples():
    english, *translations = READMES
    for translation in translations:
        for pattern in (r"^(#+) ", r"^```(\w*)"):
            assert re.findall(pattern, english.read_text(encoding="utf-8"), re.M) \
                == re.findall(pattern, translation.read_text(encoding="utf-8"), re.M)
        assert _blocks(english, "python", "json", "bash") == _blocks(translation, "python", "json", "bash")


@pytest.mark.parametrize("path", sorted(MANUAL.rglob("*.rst")), ids=_name)
def test_links_lead_to_pages_and_every_page_is_listed(path):
    targets = re.findall(r":doc:`(?:[^`<]*<)?([^`<>]+)>?`", path.read_text(encoding="utf-8"))
    assert [target for target in targets if not path.parent.joinpath(f"{target}.rst").resolve().is_file()] == []
    if path != MANUAL / "index.rst":
        listed = path.relative_to(MANUAL / path.relative_to(MANUAL).parts[0]).with_suffix("").as_posix()
        index = {"En": "En/en_index.rst", "Zh": "Zh/zh_index.rst"}.get(path.relative_to(MANUAL).parts[0], "index.rst")
        assert path == MANUAL / index or listed.split("/")[-1] in (MANUAL / index).read_text(encoding="utf-8")


@pytest.mark.parametrize("path", READMES, ids=_name)
def test_the_readmes_link_to_pages_of_the_manual(path):
    pages = re.findall(r"loaddensity\.readthedocs\.io/en/latest/([^)\s\"]+)\.html", path.read_text(encoding="utf-8"))
    assert pages
    assert [page for page in pages if not (MANUAL / f"{page}.rst").is_file()] == []


def _separates(character, *categories):
    return not character or character.isspace() or character == "\\" \
        or unicodedata.category(character) in {"Pi", "Pf", "Pd", "Po", *categories}


@pytest.mark.parametrize("path", sorted(MANUAL.rglob("*.rst")), ids=_name)
def test_inline_code_is_set_apart_as_docutils_needs_it(path):
    """``x`` right after or before a letter or an opening bracket would show its backquotes."""
    text = _RST_BLOCK.sub("", path.read_text(encoding="utf-8") + "\n")
    wrong = []
    for match in re.finditer(r"``[^`\s](?:[^`\n]*[^`\s])?``", text):
        before, after = text[match.start() - 1:match.start()], text[match.end():match.end() + 1]
        if not (_separates(before, "Ps") and _separates(after, "Pe")):
            wrong.append(before + match[0] + after)
    assert wrong == []


def test_every_field_of_an_http_task_is_explained():
    text = "".join((MANUAL / "En" / "doc" / f"{name}_doc.rst").read_text(encoding="utf-8")
                   for name in ("http_users/http_users", "scenarios/scenarios", "assertions/assertions", "auth/auth"))
    assert {field for field in _HTTP_FIELDS if f"``{field}``" not in text} == set()
