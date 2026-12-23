"""Protocols other than plain HTTP that the asyncio engine speaks natively."""

import importlib

# The module of a protocol is imported when a run uses it; its client library when the run starts.
_SESSIONS = {
    "amqp_user": ("message_sessions", "AmqpSession"),
    "apns_user": ("push_services", "ApnsSession"),
    "cassandra_user": ("rpc_sessions", "CassandraSession"),
    "coap_user": ("device_sessions", "CoapSession"),
    "consul_user": ("http_services", "ConsulSession"),
    "couchbase_user": ("rpc_sessions", "CouchbaseSession"),
    "elasticsearch_user": ("store_services", "ElasticsearchSession"),
    "etcd_user": ("store_services", "EtcdSession"),
    "fcm_user": ("push_services", "FcmSession"),
    "ftp_user": ("file_sessions", "FtpSession"),
    "fuzz_http_user": ("fuzz_session", "FuzzHttpSession"),
    "graphql_ws_user": ("websocket_sessions", "GraphQLSession"),
    "grpc_user": ("grpc_session", "GrpcSession"),
    "http3_user": ("http3_session", "Http3Session"),
    "imap_user": ("mail_sessions", "ImapSession"),
    "kafka_user": ("message_sessions", "KafkaSession"),
    "ldap_user": ("rpc_sessions", "LdapSession"),
    "memcached_user": ("memcached_session", "MemcachedSession"),
    "modbus_user": ("device_sessions", "ModbusSession"),
    "mongo_user": ("database_sessions", "MongoSession"),
    "mqtt_user": ("mqtt_session", "MqttSession"),
    "nats_user": ("message_sessions", "NatsSession"),
    "neo4j_user": ("database_sessions", "Neo4jSession"),
    "opcua_user": ("device_sessions", "OpcuaSession"),
    "pulsar_user": ("message_sessions", "PulsarSession"),
    "redis_user": ("redis_session", "RedisSession"),
    "sftp_user": ("file_sessions", "SftpSession"),
    "smtp_user": ("mail_sessions", "SmtpSession"),
    "snmp_user": ("device_sessions", "SnmpSession"),
    "soap_user": ("http_services", "SoapSession"),
    "socket_user": ("socket_session", "SocketSession"),
    "sql_user": ("database_sessions", "SqlSession"),
    "sse_user": ("http_services", "SseSession"),
    "thrift_user": ("rpc_sessions", "ThriftSession"),
    "vault_user": ("http_services", "VaultSession"),
    "webpush_user": ("push_services", "WebPushSession"),
    "websocket_user": ("websocket_sessions", "WebSocketSession"),
    "zmq_user": ("message_sessions", "ZmqSession"),
}
PROTOCOL_USERS = frozenset(_SESSIONS)


def session_class(user: str) -> type:
    """Return the :class:`~.base.ProtocolSession` subclass of a user type in ``PROTOCOL_USERS``."""
    module, name = _SESSIONS[user]
    return getattr(importlib.import_module(f"{__name__}.{module}"), name)
