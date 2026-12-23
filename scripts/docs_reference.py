"""Write the reference pages of the manual from the code and the texts in ``docs/reference``.

The code says which user types, methods, fields, commands and Python names exist, what is required and what the
defaults are. The TOML files say what they mean, in English and in Traditional Chinese. A text without a counterpart
in the code, or the other way round, ends the script with an error.

    python scripts/docs_reference.py            write the pages
    python scripts/docs_reference.py --check    only report pages that are out of date
"""

import argparse
import ast
import inspect
import json
import sys
import tomllib
from collections.abc import Callable, Iterable, Iterator, Mapping
from pathlib import Path
from types import FunctionType
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
TEXTS = ROOT / "docs" / "reference"
LANGUAGES = ("En", "Zh")
#: Parameters that only Python callers and tests can fill.
_PYTHON_PARAMETERS = frozenset({"self", "poster", "stream", "runner_quit_callback"})
#: Modules that every installation has.
_BASE_MODULES = frozenset({"je_load_density", "locust", "gevent", "requests", "httpx"}) | sys.stdlib_module_names

_GENERATED = ".. This page is written by scripts/docs_reference.py. Edit the texts in docs/reference instead."
_LABELS = {
    "types_title": ("User type reference", "使用者類型參考"),
    "types_intro": (
        "Methods and fields of every user type except the HTTP ones, which :doc:`../http_users/http_users_doc` "
        "describes. :doc:`user_types_doc` explains what all of them have in common.",
        "除了 HTTP 類型（見 :doc:`../http_users/http_users_doc`）以外，所有使用者類型的方法與欄位。"
        "共通的規則見 :doc:`user_types_doc`。"),
    "commands_title": ("Command reference", "命令參考"),
    "commands_intro": (
        "Every ``LD_*`` command with its parameters. Commands run from action files, the control socket and the MCP "
        "server; :doc:`../action_executor/action_executor_doc` explains how to write them. Most of them exist as a "
        "Python function of ``je_load_density`` too.",
        "所有 ``LD_*`` 命令與參數。命令可從動作檔、控制用 socket 與 MCP 伺服器執行，寫法見 "
        ":doc:`../action_executor/action_executor_doc`。大部分命令也有對應的 ``je_load_density`` Python 函式。"),
    "extra": ("Extra", "額外套件"),
    "extra_none": ("none", "不需要"),
    "extra_locust": ("``{0}`` (Locust only)", "``{0}``\\ （只有 Locust 需要）"),
    "extra_asyncio": ("``{0}`` (asyncio only)", "``{0}``\\ （只有 asyncio 需要）"),
    "host": ("Default ``host``", "預設 ``host``"),
    "timeout": ("Default ``timeout``", "預設 ``timeout``"),
    "seconds": ("{0:g} seconds", "{0:g} 秒"),
    "seconds_asyncio": ("{0:g} seconds; steps on Locust have no ``timeout``",
                        "{0:g} 秒；Locust 上的步驟沒有 ``timeout``"),
    "method": ("Method", "方法"),
    "field": ("Field", "欄位"),
    "meaning": ("Meaning", "說明"),
    "default_method": ("This is the default.", "這是預設方法。"),
    "required": ("**Required.**", "**必填。**"),
    "required_by": ("**Required** by {0}.", "{0} **必填**。"),
    "asyncio_only": ("Only on asyncio; Locust ignores it.", "只適用於 asyncio，Locust 會忽略。"),
    "parameters": ("Parameters: {0}.", "參數：{0}。"),
    "no_parameters": ("No parameters.", "沒有參數。"),
    "python": ("Python: ``{0}``.", "Python：``{0}``。"),
    "python_only": ("Useful from Python only: an action file cannot hold a function.",
                    "只適合在 Python 中使用：動作檔無法放入函式。"),
}


class TextMismatchError(ValueError):
    """The texts and the code do not match."""


def _load(name: str) -> dict[str, Any]:
    with (TEXTS / name).open("rb") as handle:
        return tomllib.load(handle)


def _compare(what: str, written: Iterable[str], present: Iterable[str]) -> None:
    """Refuse texts about things that do not exist, and things without a text."""
    written, present = set(written), set(present)
    if written != present:
        raise TextMismatchError(
            f"{what}: no text for {sorted(present - written)}, no code for {sorted(written - present)}")


def _width(text: str) -> int:
    """Columns that ``text`` takes, where a CJK character takes two."""
    return sum(2 if ord(character) > 0x2E7F else 1 for character in text)


def _heading(text: str, mark: str) -> list[str]:
    return [text, mark * _width(text), ""]


def _table(header: tuple[str, str], rows: Iterable[tuple[str, str]]) -> list[str]:
    lines = [".. list-table::", "   :header-rows: 1", "   :widths: 25 75", ""]
    for left, right in (header, *rows):
        lines += [f"   * - {left}", f"     - {right}"]
    return [*lines, ""]


def _sentences(*parts: str, language: int) -> str:
    return ("" if language else " ").join(part for part in parts if part)


class UserTypePage:
    """The reference of the protocol user types."""

    path = "user_types/user_type_reference.rst"

    def __init__(self) -> None:
        from je_load_density.engine.protocols import PROTOCOL_USERS, session_class
        from je_load_density.wrapper.start_wrapper.locust_start import _USER_REGISTRY

        with (ROOT / "pyproject.toml").open("rb") as handle:
            self._extras = tomllib.load(handle)["project"]["optional-dependencies"]
        self.texts = _load("user_types.toml")
        self._sessions = {user: session_class(user) for user in PROTOCOL_USERS}
        self._sources = {user: _template_source(_USER_REGISTRY[user]["actually_user"]) for user in PROTOCOL_USERS}
        grouped = [user for group in self.texts["groups"] for user in group["users"]]
        _compare("user types", self.texts["users"], PROTOCOL_USERS)
        _compare("groups of user types", grouped, PROTOCOL_USERS)

    def methods(self, user: str) -> dict[str, list[str]]:
        """Return the texts of the methods of ``user``, the ones that do the work before the shared ones."""
        texts, session = self.texts["users"][user].get("methods", {}), self._sessions[user]
        names = {name[3:] for name in dir(session) if name.startswith("do_")} - {"rpc"}
        shared = {name: text for name, text in self.texts["shared_methods"].items() if name in names - texts.keys()}
        opening = {name: shared.pop(name) for name in ("connect", "login") if name in shared}
        merged = {**opening, **texts, **shared}
        _compare(f"methods of {user}", merged, names)
        return merged

    def fields(self, user: str) -> dict[str, list[str]]:
        """Return the texts of the fields of ``user`` in the order of the TOML file."""
        texts, names = self.texts["users"][user].get("fields", {}), set(self._sessions[user].fields)
        if user == "grpc_user":
            names.add("method")  # it names the RPC there, not a kind of step
        shared = {name: text for name, text in self.texts["shared_fields"].items() if name in names - texts.keys()}
        merged = {**shared, **texts}
        _compare(f"fields of {user}", merged, names)
        return merged

    def example(self, user: str) -> list[dict[str, Any]]:
        """Return the example of ``user`` as tasks."""
        return json.loads(self.texts["users"][user]["example"])

    def _extra(self, user: str, language: int) -> str:
        own = self.texts["users"][user].get("extra")
        name = user.removesuffix("_user")
        on_asyncio = own or self._sessions[user].extra
        on_locust = own or (name if _third_party(self._sources[user]) else "")
        for extra in filter(None, (on_asyncio, on_locust)):
            if extra not in self._extras:
                raise TextMismatchError(f"{user}: pyproject.toml has no extra {extra!r}")
        if on_asyncio and on_locust:
            return f"``{on_asyncio}``"
        if on_asyncio or on_locust:
            return _LABELS["extra_asyncio" if on_asyncio else "extra_locust"][language].format(on_asyncio or on_locust)
        return _LABELS["extra_none"][language]

    def _field_notes(self, user: str, field: str, language: int) -> Iterator[str]:
        required = self._sessions[user].required
        methods = [method for method, names in required.items() if field in names]
        if methods and (len(methods) == len(self.methods(user)) or user == "grpc_user"):
            yield _LABELS["required"][language]
        elif methods:
            listed = ("、" if language else ", ").join(f"``{method}``" for method in methods)
            yield _LABELS["required_by"][language].format(listed)
        if f'"{field}"' not in self._sources[user]:
            yield _LABELS["asyncio_only"][language]

    def _facts(self, user: str, language: int) -> list[str]:
        session = self._sessions[user]
        seconds = "seconds" if '"timeout"' in self._sources[user] else "seconds_asyncio"
        facts = [("extra", self._extra(user, language)),
                 ("host", f"``{session.default_host}``" if session.default_host else ""),
                 ("timeout", _LABELS[seconds][language].format(session.default_timeout))]
        colon = "：" if language else ": "
        return [f"- {_LABELS[key][language]}{colon}{value}" for key, value in facts if value] + [""]

    def _user(self, user: str, language: int) -> list[str]:
        text, session = self.texts["users"][user], self._sessions[user]
        methods = [(f"``{name}``", _sentences(
            words[language], _LABELS["default_method"][language] if name == session.default_method else "",
            language=language)) for name, words in self.methods(user).items()]
        fields = [(f"``{name}``", _sentences(
            words[language], *self._field_notes(user, name, language), language=language))
            for name, words in self.fields(user).items()]
        lines = [f".. _{user}-{LANGUAGES[language].lower()}:", "", *_heading(user, "~"), text["summary"][language], "",
                 *self._facts(user, language)]
        if methods:
            lines += _table((_LABELS["method"][language], _LABELS["meaning"][language]), methods)
        lines += _table((_LABELS["field"][language], _LABELS["meaning"][language]), fields)
        lines += [".. code-block:: json", "",
                  *(f"    {line}" for line in text["example"].strip().splitlines()), ""]
        if "note" in text:
            lines += [text["note"][language], ""]
        return lines

    def render(self, language: int) -> str:
        """Return the page in one language."""
        lines = [_GENERATED, "", *_heading(_LABELS["types_title"][language], "="),
                 _LABELS["types_intro"][language], ""]
        for group in self.texts["groups"]:
            lines += _heading(group["name"][language], "-")
            for user in group["users"]:
                lines += self._user(user, language)
        return "\n".join(lines).rstrip() + "\n"


def _template_source(template: type) -> str:
    """Return the code of a Locust user type, together with the helper module it leaves the protocol to."""
    source = inspect.getsource(inspect.getmodule(template))
    folder = Path(inspect.getfile(template)).parent
    return source + "".join((folder / f"{helper}.py").read_text(encoding="utf-8")
                            for helper in ("_http3", "_snmp") if f"{helper} import" in source)


def _third_party(source: str) -> set[str]:
    """Return the modules a template imports that are not part of every installation."""
    modules = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            modules.add(node.module.split(".")[0])
    return modules - _BASE_MODULES


class CommandPage:
    """The reference of the ``LD_*`` commands."""

    path = "action_executor/command_reference.rst"

    def __init__(self) -> None:
        import je_load_density
        from je_load_density.utils.executor.action_executor import executor

        self.texts = _load("commands.toml")
        self._public = frozenset(je_load_density.__all__)
        self.commands = {name: _implementation(function) for name, function in executor.event_dict.items()
                         if name.startswith("LD_")}
        written = [name for group in self.texts["groups"] for name in group["commands"]]
        if len(written) != len(set(written)):
            raise TextMismatchError("a command has two texts")
        _compare("commands", written, self.commands)

    def parameters(self, command: str) -> Mapping[str, inspect.Parameter]:
        """Return the parameters of ``command`` that an action file can fill."""
        found = inspect.signature(self.commands[command]).parameters
        return {name: value for name, value in found.items() if name not in _PYTHON_PARAMETERS}

    def _command(self, name: str, text: list[str], language: int) -> list[str]:
        listed = ("、" if language else ", ").join(map(_parameter, self.parameters(name).values()))
        parameters = _LABELS["parameters"][language].format(listed) if listed else _LABELS["no_parameters"][language]
        function = self.commands[name].__name__
        python = _LABELS["python"][language].format(function) if function in self._public else ""
        only = _LABELS["python_only"][language] if name in self.texts["python_only"] else ""
        return [f"``{name}``", f"    {_sentences(text[language], only, language=language)}", "",
                f"    {_sentences(parameters, python, language=language)}", ""]

    def render(self, language: int) -> str:
        """Return the page in one language."""
        lines = [_GENERATED, "", *_heading(_LABELS["commands_title"][language], "="),
                 _LABELS["commands_intro"][language], ""]
        for group in self.texts["groups"]:
            lines += _heading(group["name"][language], "-")
            for name, text in group["commands"].items():
                lines += self._command(name, text, language)
        return "\n".join(lines).rstrip() + "\n"


def _implementation(function: Callable[..., Any]) -> Callable[..., Any]:
    """Follow a command that imports its implementation when it is called."""
    if isinstance(function, FunctionType) and function.__closure__:
        captured = dict(zip(function.__code__.co_freevars, function.__closure__, strict=True))
        if captured.keys() >= {"module", "attribute"}:
            from importlib import import_module

            # Security audit: both names are literals of the command registry in this repository.
            # nosemgrep: python.lang.security.audit.non-literal-import.non-literal-import
            module = import_module(captured["module"].cell_contents)
            return getattr(module, captured["attribute"].cell_contents)
    return function


def _parameter(parameter: inspect.Parameter) -> str:
    if parameter.kind in (parameter.VAR_POSITIONAL, parameter.VAR_KEYWORD):
        return f"``{'*' * (1 + (parameter.kind is parameter.VAR_KEYWORD))}{parameter.name}``"
    if parameter.default is parameter.empty:
        return f"``{parameter.name}``"
    return f"``{parameter.name}={parameter.default!r}``"


class ApiPage:
    """The Python names that ``je_load_density`` exports; Sphinx adds their signatures and docstrings."""

    path = ROOT / "docs" / "source" / "api" / "python_api.rst"

    def __init__(self) -> None:
        import je_load_density

        self._package = je_load_density
        self.groups = _load("python_api.toml")["groups"]
        self.names: dict[str, list[str]] = {group["title"]: [] for group in self.groups}
        for name in sorted(je_load_density.__all__, key=str.lower):
            module = _module_of(getattr(je_load_density, name), name)
            if module.startswith("je_load_density."):  # TaskSet and task are Locust's
                self.names[self._group_of(module)].append(name)

    def _group_of(self, module: str) -> str:
        area = module.removeprefix("je_load_density.") + "."
        for group in self.groups:
            if any(area.startswith(f"{prefix}.") for prefix in group["areas"]):
                return group["title"]
        raise TextMismatchError(f"python_api.toml has no group for {module}")

    def render(self) -> str:
        """Return the page."""
        lines = [_GENERATED, "", *_heading("Python API", "="),
                 "Everything here can be imported from ``je_load_density``. ``TaskSet``, ``SequentialTaskSet`` and "
                 "``task`` can too; they are Locust's.", "", ".. currentmodule:: je_load_density", ""]
        for title, names in self.names.items():
            lines += _heading(title, "-")
            for name in names:
                value = getattr(self._package, name)
                if inspect.isclass(value):
                    lines += [f".. autoclass:: {name}", "   :members:", ""]
                else:
                    lines += [f".. {'autofunction' if inspect.isroutine(value) else 'autodata'}:: {name}", ""]
        return "\n".join(lines).rstrip() + "\n"


def _module_of(value: Any, name: str) -> str:
    """Return the module that defines an exported name; an object such as ``executor`` has the one of its class."""
    module = getattr(value, "__module__", None) or type(value).__module__
    if not isinstance(module, str):
        raise TextMismatchError(f"{name} has no module")
    return module


def pages() -> Iterator[tuple[Path, str]]:
    """Yield the path and the content of every reference page."""
    api = ApiPage()
    yield api.path, api.render()
    for page in (UserTypePage(), CommandPage()):
        for number, language in enumerate(LANGUAGES):
            yield ROOT / "docs" / "source" / language / "doc" / page.path, page.render(number)


def main() -> int:
    """Write the pages, or tell which are out of date."""
    parser = argparse.ArgumentParser(description="Write the reference pages of the manual.")
    parser.add_argument("--check", action="store_true", help="only report pages that are out of date")
    check, stale = parser.parse_args().check, 0
    for path, content in pages():
        if path.exists() and path.read_text(encoding="utf-8") == content:
            continue
        stale += 1
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8", newline="\n")
        print(f"{'out of date' if check else 'written'}: {path.relative_to(ROOT).as_posix()}")
    return 1 if check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
