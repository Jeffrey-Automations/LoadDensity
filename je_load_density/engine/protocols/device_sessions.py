"""Protocols of devices and industrial controllers: Modbus, OPC-UA, CoAP and SNMP."""

import asyncio
from collections.abc import Mapping
from contextlib import AsyncExitStack
from typing import Any, ClassVar
from weakref import WeakKeyDictionary

from je_load_density.engine.protocols.base import ClientSession, ProtocolSession
from je_load_density.wrapper.user_template._common import modbus_unit, opcua_node, payload_bytes
from je_load_density.wrapper.user_template._snmp import new_engine, snmp_get, snmp_walk


class ModbusSession(ClientSession):
    """Modbus TCP registers."""

    request_type = "MODBUS"
    default_host = "127.0.0.1"
    fields = frozenset({"host", "port", "unit", "address", "count", "value"})
    library = "pymodbus.client"
    extra = "modbus"

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create a client that sends each request once."""
        return self.load_library().AsyncModbusTcpClient(
            step.get("host") or self.host, port=int(step.get("port", 502)), retries=0, reconnect_delay=0,
            timeout=float(step.get("timeout", self.default_timeout)))

    async def start(self, client: Any, _step: Mapping[str, Any]) -> None:
        """Connect."""
        if not await client.connect():
            raise ConnectionError("modbus connect failed")

    def usable(self, client: Any) -> bool:
        """The client does not reconnect by itself."""
        return client.connected

    async def shut(self, client: Any) -> None:
        """Close the socket."""
        client.close()

    async def _call(self, step: Mapping[str, Any], function: str, **arguments: int) -> Any:
        call = getattr(await self.client(step), function)
        response = await call(address=int(step.get("address", 0)), **arguments, **modbus_unit(call, step))
        if response.isError():
            raise RuntimeError(str(response))
        return response

    async def do_read_holding(self, step: Mapping[str, Any]) -> int:
        """Read ``count`` holding registers."""
        response = await self._call(step, "read_holding_registers", count=int(step.get("count", 1)))
        return len(response.registers) * 2

    async def do_write_register(self, step: Mapping[str, Any]) -> int:
        """Write one register."""
        await self._call(step, "write_register", value=int(step.get("value", 0)))
        return 2


class OpcuaSession(ClientSession):
    """OPC-UA nodes."""

    request_type = "OPC-UA"
    default_host = "opc.tcp://127.0.0.1:4840/freeopcua/server/"
    default_timeout = 10.0
    fields = frozenset({"url", "node_id", "value"})
    required = {"read": ("node_id",), "write": ("node_id", "value")}
    library = "asyncua"
    extra = "opcua"

    def build(self, step: Mapping[str, Any]) -> Any:
        """Create the client."""
        return self.load_library().Client(url=step.get("url") or self.host)

    async def start(self, client: Any, _step: Mapping[str, Any]) -> None:
        """Connect and open a session."""
        await client.connect()

    async def shut(self, client: Any) -> None:
        """Close the session and the connection."""
        await client.disconnect()

    async def do_read(self, step: Mapping[str, Any]) -> int:
        """Read a node's value."""
        return len(str(await opcua_node(await self.client(step), step["node_id"]).read_value()))

    async def do_write(self, step: Mapping[str, Any]) -> int:
        """Write a node's value."""
        await opcua_node(await self.client(step), step["node_id"]).write_value(step["value"])
        return len(str(step["value"]))

    async def do_browse(self, step: Mapping[str, Any]) -> int:
        """Count a node's children."""
        return len(await opcua_node(await self.client(step), step.get("node_id", "i=85")).get_children())

    do_disconnect = ClientSession.do_close


class CoapSession(ClientSession):
    """CoAP requests; one UDP endpoint per user."""

    request_type = "COAP"
    default_method = "get"
    default_host = "coap://127.0.0.1"
    fields = frozenset({"uri", "payload"})
    required = dict.fromkeys(("get", "post", "put", "delete"), ("uri",))
    library = "aiocoap"
    extra = "coap"

    def label(self, _method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its URI."""
        uri = str(step.get("uri", ""))
        return uri, uri

    async def client(self, _step: Mapping[str, Any]) -> Any:
        """Return the user's endpoint."""
        if self._client is None:
            self._client = await self.load_library().Context.create_client_context()
        return self._client

    async def shut(self, client: Any) -> None:
        """Close the endpoint."""
        await client.shutdown()

    async def _request(self, step: Mapping[str, Any]) -> int:
        aiocoap = self.load_library()
        code = getattr(aiocoap.Code, self.method_of(step).upper())
        message = aiocoap.Message(code=code, uri=step["uri"], payload=payload_bytes(step.get("payload", "")))
        response = await (await self.client(step)).request(message).response
        if not response.code.is_successful():
            raise RuntimeError(f"CoAP {response.code}")
        return len(response.payload)

    do_get = do_post = do_put = do_delete = _request


class SnmpSession(ProtocolSession):
    """SNMP v1 reads. All users of a run share one SNMP engine, because creating one takes a tenth of a second."""

    request_type = "SNMP"
    default_host = "127.0.0.1"
    fields = frozenset({"host", "port", "community", "oid"})
    required = dict.fromkeys(("get", "walk"), ("oid",))
    library = "pysnmp.hlapi.v3arch.asyncio"
    extra = "snmp"
    _engines: ClassVar[WeakKeyDictionary[asyncio.AbstractEventLoop, Any]] = WeakKeyDictionary()

    @classmethod
    async def prepare(cls, resources: AsyncExitStack) -> None:
        """Create the engine, unless another part of this event loop did."""
        loop = asyncio.get_running_loop()
        if loop not in cls._engines:
            engine = cls._engines[loop] = new_engine()
            resources.callback(engine.close_dispatcher)
            resources.callback(cls._engines.pop, loop)

    def label(self, method: str, step: Mapping[str, Any]) -> tuple[str, str]:
        """Name the request after its object."""
        return str(step.get("oid", method)), str(step.get("oid", method))

    def _arguments(self, step: Mapping[str, Any]) -> tuple[Any, dict[str, Any]]:
        """Send each request once and wait as long as the step allows."""
        timeout = float(step.get("timeout", self.default_timeout))
        return self._engines[asyncio.get_running_loop()], {"host": self.host, **step, "retries": 0, "timeout": timeout}

    async def do_get(self, step: Mapping[str, Any]) -> int:
        """Read one object."""
        return await snmp_get(*self._arguments(step))

    async def do_walk(self, step: Mapping[str, Any]) -> int:
        """Read the objects below ``oid``."""
        return await snmp_walk(*self._arguments(step))
