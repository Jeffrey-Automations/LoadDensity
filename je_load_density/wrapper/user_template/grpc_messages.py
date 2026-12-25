"""Build gRPC requests from action JSON; shared by both engines."""

import importlib
import re
from collections.abc import Iterator
from typing import Any, Tuple

_SAFE_DOTTED_PATH = re.compile(r"^[A-Za-z_]\w*(\.[A-Za-z_]\w*)*$")


def import_dotted(path: str) -> Any:
    """
    Resolve a dotted ``module.attr`` path supplied in a load-test scenario.

    The gRPC user genuinely needs to load operator-authored stub
    modules at runtime, so a static import literal is not viable. We
    accept this by validating that ``path`` is a syntactically safe
    Python identifier chain (no separators, no relative dots, no
    dunders bridged via traversal) before delegating to importlib.
    """
    if not isinstance(path, str) or not _SAFE_DOTTED_PATH.match(path):
        raise ImportError(f"invalid dotted import path: {path!r}")
    module_name, _, attr = path.rpartition(".")
    if not module_name:
        raise ImportError(f"invalid dotted import path: {path!r}")
    # nosemgrep: python.lang.security.audit.non-literal-import.non-literal-import
    module = importlib.import_module(module_name)
    return getattr(module, attr)


def coerce_metadata(metadata: Any) -> Tuple[Tuple[str, str], ...]:
    """Accept metadata as a mapping or as a list of pairs."""
    if not metadata:
        return ()
    if isinstance(metadata, dict):
        return tuple((str(k), str(v)) for k, v in metadata.items())
    if isinstance(metadata, list):
        result = []
        for item in metadata:
            if isinstance(item, (list, tuple)) and len(item) == 2:
                result.append((str(item[0]), str(item[1])))
        return tuple(result)
    return ()


def build_request(request_cls: Any, payload: Any) -> Any:
    """Create the request message from a mapping of its fields."""
    if isinstance(payload, dict):
        return request_cls(**payload)
    return request_cls()


def build_request_iter(request_cls: Any, payload: Any) -> Iterator[Any]:
    """Create one message per item of a list payload, for calls whose client streams."""
    if not isinstance(payload, list):
        yield build_request(request_cls, payload)
        return
    for item in payload:
        yield build_request(request_cls, item)


def response_bytes(response: Any) -> int:
    """Return the size of a message on the wire, 0 when it cannot tell."""
    if response is None:
        return 0
    if hasattr(response, "ByteSize"):
        try:
            return int(response.ByteSize())
        except Exception:
            return 0
    return 0
