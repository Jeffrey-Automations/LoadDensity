"""
``LD_add_package_to_executor``: je_action_core's package manager with LoadDensity's settings (functions only,
registered under their bare names, ASCII dotted names only, problems printed to stderr, the package gate closed
to every package that was not allowed).
"""
import os
from inspect import isfunction
from sys import stderr
from types import ModuleType
from typing import Any, Optional

from je_action_core import MemberNaming, PackageManagerSettings, is_module_name
from je_action_core import PackageManager as _CorePackageManager

from je_load_density.utils.exception.exceptions import LoadDensityTestExecuteException


ALLOWED_PACKAGES_VARIABLE = "LOAD_DENSITY_ALLOWED_PACKAGES"


def _print_error(message: str) -> None:
    print(message, file=stderr)


def _packages_allowed_by_environment() -> set[str]:
    """Return the comma-separated packages of ``LOAD_DENSITY_ALLOWED_PACKAGES``.

    Whoever starts the process sets it, so an action file still cannot open its own gate.
    """
    names = {name.strip() for name in os.environ.get(ALLOWED_PACKAGES_VARIABLE, "").split(",")} - {""}
    for name in sorted(names):
        if not is_module_name(name):
            _print_error(f"{ALLOWED_PACKAGES_VARIABLE}: ignored {name!r}, which is not a package name")
    return {name for name in names if is_module_name(name)}


_SETTINGS = PackageManagerSettings(
    naming=MemberNaming.BARE,
    predicates=(isfunction,),
    name_check=is_module_name,
    refused=LoadDensityTestExecuteException,
    log_error=_print_error,
)


class PackageManager(_CorePackageManager):
    """
    套件管理器
    Package Manager

    用於動態載入套件並將其函式加入到 Executor 的事件字典。
    Loads packages and registers their functions into an Executor (je_action_core's package manager).
    """

    def __init__(self) -> None:
        super().__init__(_SETTINGS)
        self.allow_arbitrary_packages = False
        self.allow_packages(*_packages_allowed_by_environment())

    def load_package_if_available(self, package: str) -> Optional[ModuleType]:
        """
        嘗試載入套件 (Try to load a package)

        :param package: 套件名稱 (Package name)
        :return: 套件模組或 None (Loaded module or None)
        """
        return self.check_package(package)

    def add_package_to_executor(self, package: Any) -> None:
        """
        將套件的所有函式加入 Executor 的事件字典
        Add all functions from a package into the Executor's event dictionary

        :param package: 套件名稱 (Package name)
        :raises LoadDensityTestExecuteException: the package gate refused the package before importing it
        """
        try:
            super().add_package_to_executor(package)
        except LoadDensityTestExecuteException as error:
            raise LoadDensityTestExecuteException(
                f"{error}. Without a host program, list the package in the environment variable "
                f"{ALLOWED_PACKAGES_VARIABLE} of the process that runs the action file") from error


# 建立全域 PackageManager 實例
# Create global PackageManager instance
package_manager = PackageManager()
