import time
from typing import Any, Dict

from locust import User, between, task

from je_load_density.utils.logging.loggin_instance import load_density_logger
from je_load_density.utils.parameterization import (
    parameter_resolver,
    register_csv_sources,
    register_variables,
)
from je_load_density.wrapper.proxy.proxy_user import locust_wrapper_proxy
from je_load_density.wrapper.user_template._common import request_start_epoch, run_template_tasks
from je_load_density.wrapper.user_template.grpc_messages import (
    build_request,
    build_request_iter,
    coerce_metadata,
    import_dotted,
    response_bytes,
)


def set_wrapper_grpc_user(user_detail_dict: Dict[str, Any], **kwargs) -> type:
    """
    設定 gRPC User 的代理使用者
    Configure gRPC User proxy
    """
    if isinstance(kwargs.get("variables"), dict):
        register_variables(kwargs["variables"])
    if isinstance(kwargs.get("csv_sources"), list):
        register_csv_sources(kwargs["csv_sources"])

    locust_wrapper_proxy.get_user("grpc_user").configure(user_detail_dict, **kwargs)
    return GrpcUserWrapper


class GrpcUserWrapper(User):
    """
    Locust gRPC User 包裝類別
    Locust gRPC User wrapper class

    Each task entry should look like::

        {
            "name": "say_hello",
            "stub_path": "pkg.greeter_pb2_grpc.GreeterStub",
            "request_path": "pkg.greeter_pb2.HelloRequest",
            "method": "SayHello",
            "payload": {"name": "world"},
            "metadata": [["x-token", "..."]],
            "timeout": 10
        }
    """

    host = "localhost:50051"
    wait_time = between(0.1, 0.2)

    def __init__(self, environment):
        super().__init__(environment)
        self._channel = None
        self._target = ""

    def _ensure_grpc(self):
        try:
            import grpc
        except ImportError as error:
            raise RuntimeError("grpcio is required for GrpcUser") from error
        return grpc

    def _ensure_channel(self, target: str):
        grpc = self._ensure_grpc()
        if self._channel is None or self._target != target:
            if self._channel is not None:
                try:
                    self._channel.close()
                except Exception as error:
                    load_density_logger.debug(f"grpc channel close before reconnect failed: {error!r}")
            self._channel = grpc.insecure_channel(target)
            self._target = target
        return self._channel

    def _fire(self, name: str, target: str, start: float, length: int, exception: Exception = None) -> None:
        self.environment.events.request.fire(
            request_type="GRPC",
            name=name,
            response_time=(time.monotonic() - start) * 1000,
            response_length=length,
            exception=exception,
            context={},
            url=target,
            response=None,
            start_time=request_start_epoch(start),
        )

    def _do_step(self, raw_task: Dict[str, Any]) -> None:
        step = parameter_resolver.resolve(raw_task)
        target = step.get("target") or step.get("host") or self.host
        method_name = step.get("method", "")
        stub_path = step.get("stub_path", "")
        request_path = step.get("request_path", "")
        payload = step.get("payload") or {}
        metadata = coerce_metadata(step.get("metadata"))
        timeout = float(step.get("timeout", 10))
        name = step.get("name") or f"{stub_path}.{method_name}"
        rpc_kind = str(step.get("rpc", "unary")).lower()

        start = time.monotonic()
        try:
            channel = self._ensure_channel(target)
            stub_cls = import_dotted(stub_path)
            request_cls = import_dotted(request_path)
            stub = stub_cls(channel)
            rpc = getattr(stub, method_name)

            length = _invoke_rpc(rpc, request_cls, payload, metadata, timeout, rpc_kind)
            self._fire(name, target, start, length)
        except Exception as error:
            self._fire(name, target, start, 0, error)

    @task
    def run_tasks(self) -> None:
        run_template_tasks("grpc_user", self._do_step)


def _drain_stream(iterator) -> int:
    total = 0
    for item in iterator:
        total += response_bytes(item)
    return total


def _invoke_rpc(rpc, request_cls, payload, metadata, timeout: float, rpc_kind: str) -> int:
    if rpc_kind == "server_stream":
        request = build_request(request_cls, payload)
        return _drain_stream(rpc(request, timeout=timeout, metadata=metadata))
    if rpc_kind == "client_stream":
        response = rpc(build_request_iter(request_cls, payload),
                        timeout=timeout, metadata=metadata)
        return response_bytes(response)
    if rpc_kind in {"bidi", "bidirectional", "bidi_stream"}:
        return _drain_stream(
            rpc(build_request_iter(request_cls, payload),
                 timeout=timeout, metadata=metadata)
        )
    request = build_request(request_cls, payload)
    response = rpc(request, timeout=timeout, metadata=metadata)
    return response_bytes(response)
