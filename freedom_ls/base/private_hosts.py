"""Resolve a host and refuse one that sits on a private network."""

import ipaddress
import socket

# A NAT64 gateway forwards an address in this range to the IPv4 address in its last 32 bits.
_NAT64_PREFIX = ipaddress.IPv6Network("64:ff9b::/96")


class PrivateHostError(Exception):
    """The host resolves to an address on a private network."""

    def __init__(self, hostname: str, address: str) -> None:
        super().__init__(f"{hostname} resolves to the private address {address}")
        self.hostname = hostname
        self.address = address


def _is_public(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if isinstance(ip, ipaddress.IPv6Address) and ip in _NAT64_PREFIX:
        ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
    # `is_global` is true for multicast addresses.
    return ip.is_global and not ip.is_multicast


def public_addresses(hostname: str, port: int) -> list[str]:
    """The addresses the host resolves to.

    Raise `PrivateHostError` if any is not public: private, loopback, link-local,
    shared or multicast.
    `socket.gaierror` propagates for a host that does not resolve.
    """
    addresses: list[str] = []
    for addr_info in socket.getaddrinfo(hostname, port):
        address = str(addr_info[4][0])
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if not _is_public(ip):
            raise PrivateHostError(hostname, address)
        addresses.append(address)
    return addresses
