"""SNMP requests that both engines send, with the asyncio API of pysnmp 7."""

from types import ModuleType
from typing import Any, Mapping, Tuple


def import_pysnmp() -> ModuleType:
    """Import pysnmp's asyncio API, or say how to install it."""
    try:
        from pysnmp.hlapi.v3arch import asyncio as hlapi
    except ImportError as error:
        raise RuntimeError(
            "pysnmp 7 or later is required for SnmpUser; install with: pip install je_load_density[snmp]"
        ) from error
    return hlapi


def new_engine() -> Any:
    """Create an SNMP engine, which reads pysnmp's MIB files."""
    try:
        return import_pysnmp().SnmpEngine()
    except UnicodeDecodeError as error:
        raise RuntimeError("pysnmp reads its MIB files with the system's text encoding, which does not fit here; "
                           "set the environment variable PYTHONUTF8=1 and start Python again") from error


async def _arguments(hlapi: ModuleType, engine: Any, step: Mapping[str, Any]) -> Tuple[Any, ...]:
    target = await hlapi.UdpTransportTarget.create(
        (step["host"], int(step.get("port", 161))),
        timeout=float(step.get("timeout", 1.0)), retries=int(step.get("retries", 5)))
    return (engine, hlapi.CommunityData(step.get("community", "public"), mpModel=0), target, hlapi.ContextData(),
            hlapi.ObjectType(hlapi.ObjectIdentity(step["oid"])))


def _size(answer: Tuple[Any, ...]) -> int:
    """Return the length of the values in an answer; raise when it reports an error."""
    indication, status, _index, values = answer
    if indication:
        raise RuntimeError(str(indication))
    if status:
        raise RuntimeError(str(status.prettyPrint()))
    return sum(len(str(value)) for value in values)


async def snmp_get(engine: Any, step: Mapping[str, Any]) -> int:
    """Read the object ``oid``."""
    hlapi = import_pysnmp()
    return _size(await hlapi.get_cmd(*await _arguments(hlapi, engine, step)))


async def snmp_walk(engine: Any, step: Mapping[str, Any]) -> int:
    """Read every object below ``oid``."""
    hlapi = import_pysnmp()
    answers = hlapi.walk_cmd(*await _arguments(hlapi, engine, step), lexicographicMode=False)
    return sum([_size(answer) async for answer in answers])
