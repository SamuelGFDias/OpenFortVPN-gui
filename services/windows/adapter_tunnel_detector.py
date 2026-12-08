"""`TunnelStateDetector` para Windows: observa apenas o adaptador criado por este app.

Olhar só o adaptador de nome fixo evita falso positivo com outros túneis da máquina
(Tailscale, FortiClient etc.). O adaptador só conta como túnel ativo quando está "up" e já
recebeu um endereço IPv4 do servidor.
"""

import ctypes
import sys
from collections.abc import Callable

from core.interfaces.tunnel_state_detector import TunnelStateDetector
from services.windows.paths import ADAPTER_NAME

_AF_INET = 2
_ERROR_BUFFER_OVERFLOW = 111
_ERROR_NO_DATA = 232
_IF_OPER_STATUS_UP = 1


class AdapterTunnelDetector(TunnelStateDetector):
    def __init__(
        self,
        adapter_name: str = ADAPTER_NAME,
        list_adapters: Callable[[], list[tuple[str, bool, list[str]]]] | None = None,
    ) -> None:
        self._adapter_name = adapter_name
        self._list_adapters = list_adapters or list_adapters_ipv4

    def snapshot(self) -> frozenset[str]:
        for name, is_up, addresses in self._list_adapters():
            if name != self._adapter_name or not is_up:
                continue
            if any(not address.startswith("169.254.") for address in addresses):
                return frozenset({name})
        return frozenset()

    def detect_new_interface(self, baseline: frozenset[str]) -> str | None:
        return next(iter(self.snapshot() - baseline), None)

    def is_interface_present(self, name: str) -> bool:
        return name in self.snapshot()


def list_adapters_ipv4() -> list[tuple[str, bool, list[str]]]:
    """Devolve (nome amigável, está "up", endereços IPv4) de cada adaptador de rede."""
    if sys.platform != "win32":
        return []
    from ctypes import wintypes

    class SOCKET_ADDRESS(ctypes.Structure):
        _fields_ = [("lpSockaddr", ctypes.c_void_p), ("iSockaddrLength", ctypes.c_int)]

    class UNICAST_ADDRESS(ctypes.Structure):
        pass

    UNICAST_ADDRESS._fields_ = [
        ("Length", wintypes.ULONG),
        ("Flags", wintypes.DWORD),
        ("Next", ctypes.POINTER(UNICAST_ADDRESS)),
        ("Address", SOCKET_ADDRESS),
    ]

    # Só o começo de IP_ADAPTER_ADDRESSES: o acesso é por ponteiro, o resto não é lido.
    class ADAPTER(ctypes.Structure):
        pass

    ADAPTER._fields_ = [
        ("Length", wintypes.ULONG),
        ("IfIndex", wintypes.DWORD),
        ("Next", ctypes.POINTER(ADAPTER)),
        ("AdapterName", ctypes.c_char_p),
        ("FirstUnicastAddress", ctypes.POINTER(UNICAST_ADDRESS)),
        ("FirstAnycastAddress", ctypes.c_void_p),
        ("FirstMulticastAddress", ctypes.c_void_p),
        ("FirstDnsServerAddress", ctypes.c_void_p),
        ("DnsSuffix", ctypes.c_wchar_p),
        ("Description", ctypes.c_wchar_p),
        ("FriendlyName", ctypes.c_wchar_p),
        ("PhysicalAddress", ctypes.c_ubyte * 8),
        ("PhysicalAddressLength", wintypes.ULONG),
        ("Flags", wintypes.ULONG),
        ("Mtu", wintypes.ULONG),
        ("IfType", wintypes.ULONG),
        ("OperStatus", ctypes.c_int),
    ]

    iphlpapi = ctypes.WinDLL("iphlpapi")
    size = wintypes.ULONG(16 * 1024)
    for _attempt in range(3):
        buffer = ctypes.create_string_buffer(size.value)
        result = iphlpapi.GetAdaptersAddresses(_AF_INET, 0, None, buffer, ctypes.byref(size))
        if result != _ERROR_BUFFER_OVERFLOW:
            break
    if result == _ERROR_NO_DATA:
        return []
    if result != 0:
        raise ctypes.WinError(result)

    adapters = []
    node = ctypes.cast(buffer, ctypes.POINTER(ADAPTER))
    while node:
        adapter = node.contents
        addresses = []
        unicast = adapter.FirstUnicastAddress
        while unicast:
            sockaddr = unicast.contents.Address.lpSockaddr
            if sockaddr:
                # sockaddr_in: família (2 bytes), porta (2 bytes), endereço (4 bytes).
                raw = ctypes.string_at(sockaddr, 8)
                if int.from_bytes(raw[:2], "little") == _AF_INET:
                    addresses.append(".".join(str(byte) for byte in raw[4:8]))
            unicast = unicast.contents.Next
        adapters.append(
            (adapter.FriendlyName, adapter.OperStatus == _IF_OPER_STATUS_UP, addresses)
        )
        node = adapter.Next
    return adapters
