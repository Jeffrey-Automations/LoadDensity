"""Protocols other than plain HTTP that the asyncio engine speaks natively."""

import importlib

# The module of a protocol is imported when a run uses it; its client library when the run starts.
_SESSIONS = {
    "apns_user": ("push_services", "ApnsSession"),
    "consul_user": ("http_services", "ConsulSession"),
    "elasticsearch_user": ("store_services", "ElasticsearchSession"),
    "etcd_user": ("store_services", "EtcdSession"),
    "fcm_user": ("push_services", "FcmSession"),
    "fuzz_http_user": ("fuzz_session", "FuzzHttpSession"),
    "graphql_ws_user": ("websocket_sessions", "GraphQLSession"),
    "grpc_user": ("grpc_session", "GrpcSession"),
    "redis_user": ("redis_session", "RedisSession"),
    "soap_user": ("http_services", "SoapSession"),
    "socket_user": ("socket_session", "SocketSession"),
    "sse_user": ("http_services", "SseSession"),
    "vault_user": ("http_services", "VaultSession"),
    "webpush_user": ("push_services", "WebPushSession"),
    "websocket_user": ("websocket_sessions", "WebSocketSession"),
}
PROTOCOL_USERS = frozenset(_SESSIONS)


def session_class(user: str) -> type:
    """Return the :class:`~.base.ProtocolSession` subclass of a user type in ``PROTOCOL_USERS``."""
    module, name = _SESSIONS[user]
    return getattr(importlib.import_module(f"{__name__}.{module}"), name)
