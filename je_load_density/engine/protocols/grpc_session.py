"""gRPC calls through generated stubs."""

from collections.abc import Mapping
from typing import Any

from je_load_density.engine.name_lookup import threads_are_greenlets
from je_load_density.engine.protocols.base import ProtocolSession
from je_load_density.wrapper.user_template.grpc_messages import (
    build_request,
    build_request_iter,
    coerce_metadata,
    import_dotted,
    response_bytes,
)

_BIDIRECTIONAL = frozenset({"bidi", "bidirectional", "bidi_stream"})


def _import_grpc():
    try:
        from grpc import aio
    except ImportError as error:
        raise RuntimeError("grpcio is required for grpc_user; install je_load_density[grpc]") from error
    return aio


class GrpcSession(ProtocolSession):
    """``method`` names the RPC, so every step is performed by :meth:`do_rpc`."""

    request_type = "GRPC"
    default_host = "localhost:50051"
    default_timeout = 10.0
    fields = frozenset({"target", "host", "stub_path", "request_path", "payload", "metadata", "rpc"})
    required = {"rpc": ("method", "stub_path", "request_path")}

    def __init__(self, host: str = "", connection: Mapping[str, Any] | None = None) -> None:
        super().__init__(host, connection)
        self._channel = None
        self._target = ""

    @staticmethod
    def check_installed() -> None:
        """The client library is an extra, and it needs a thread that gevent did not replace."""
        _import_grpc()
        if threads_are_greenlets():
            raise RuntimeError("grpc_user cannot run on the asyncio engine in a process that imported Locust; "
                               "start this run in a process of its own")

    @classmethod
    def method_of(cls, _step: Mapping[str, Any]) -> str:
        """All RPCs go through one method."""
        return "rpc"

    def _address(self, step: Mapping[str, Any]) -> str:
        return str(step.get("target") or step.get("host") or self.host)

    def label(self, _method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after the stub and its RPC."""
        return f"{step.get('stub_path')}.{step.get('method')}", self._address(step)

    async def close(self) -> None:
        """Close the channel."""
        channel, self._channel = self._channel, None
        if channel is not None:
            await channel.close()

    async def do_rpc(self, step: Mapping[str, Any]) -> int:
        """Call the RPC; ``rpc`` tells which side streams."""
        target = self._address(step)
        if self._channel is None or self._target != target:
            await self.close()
            self._channel = _import_grpc().insecure_channel(target)
            self._target = target
        call = getattr(import_dotted(step["stub_path"])(self._channel), step["method"])
        request_class, payload = import_dotted(step["request_path"]), step.get("payload") or {}
        kind = str(step.get("rpc", "unary")).lower()
        client_streams = kind == "client_stream" or kind in _BIDIRECTIONAL
        request = (build_request_iter if client_streams else build_request)(request_class, payload)
        answer = call(request, metadata=coerce_metadata(step.get("metadata")))
        if kind == "server_stream" or kind in _BIDIRECTIONAL:
            return sum([response_bytes(item) async for item in answer])
        return response_bytes(await answer)
