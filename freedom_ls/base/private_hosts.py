"""Resolve a host and refuse one that sits on a private network."""

import ipaddress
import socket


class PrivateHostError(Exception):
    """The host resolves to an address on a private network."""

    def __init__(self, hostname: str, address: str) -> None:
        super().__init__(f"{hostname} resolves to the private address {address}")
        self.hostname = hostname
        self.address = address


def public_addresses(hostname: str, port: int) -> list[str]:
    """The addresses the host resolves to.

    Raise `PrivateHostError` if any is private, loopback or link-local.
    `socket.gaierror` propagates for a host that does not resolve.
    """
    addresses: list[str] = []
    for addr_info in socket.getaddrinfo(hostname, port):
        address = str(addr_info[4][0])
        try:
            ip = ipaddress.ip_address(address)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            raise PrivateHostError(hostname, address)
        addresses.append(address)
    return addresses
