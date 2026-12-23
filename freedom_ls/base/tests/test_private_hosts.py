import socket
from contextlib import AbstractContextManager
from unittest import mock

import pytest

from freedom_ls.base.private_hosts import PrivateHostError, public_addresses


def _answer(*addresses: str) -> AbstractContextManager[mock.MagicMock]:
    return mock.patch(
        "freedom_ls.base.private_hosts.socket.getaddrinfo",
        return_value=[
            (socket.AF_INET, socket.SOCK_STREAM, 0, "", (address, 443))
            for address in addresses
        ],
    )


@pytest.mark.parametrize(
    "address",
    ["10.0.0.5", "172.16.0.1", "192.168.1.1", "127.0.0.1", "169.254.169.254", "::1"],
)
def test_a_host_on_a_private_loopback_or_link_local_address_is_refused(
    address: str,
) -> None:
    # Arrange / Act / Assert
    with _answer(address), pytest.raises(PrivateHostError):
        public_addresses("internal.example", 443)


@pytest.mark.parametrize(
    "address",
    [
        "100.100.100.200",
        "64:ff9b::a9fe:a9fe",
        "64:ff9b::a00:5",
        "224.0.0.1",
        "ff02::1",
    ],
    ids=[
        "shared-space",
        "nat64-link-local",
        "nat64-private",
        "multicast",
        "multicast6",
    ],
)
def test_a_host_on_any_other_address_that_is_not_public_is_refused(
    address: str,
) -> None:
    # Arrange / Act / Assert
    with _answer(address), pytest.raises(PrivateHostError):
        public_addresses("internal.example", 443)


def test_a_public_address_reached_through_nat64_is_accepted() -> None:
    # Arrange / Act
    with _answer("64:ff9b::5db8:d822"):
        addresses = public_addresses("example.com", 443)
    # Assert
    assert addresses == ["64:ff9b::5db8:d822"]


def test_a_host_with_one_private_address_among_public_ones_is_refused() -> None:
    # Arrange / Act / Assert
    with _answer("93.184.216.34", "10.0.0.5"), pytest.raises(PrivateHostError):
        public_addresses("mixed.example", 443)


def test_a_public_host_gives_its_addresses() -> None:
    # Arrange / Act
    with _answer("93.184.216.34", "93.184.216.35"):
        addresses = public_addresses("example.com", 443)
    # Assert
    assert addresses == ["93.184.216.34", "93.184.216.35"]


def test_a_host_that_does_not_resolve_raises_gaierror() -> None:
    # Arrange / Act / Assert
    with (
        mock.patch(
            "freedom_ls.base.private_hosts.socket.getaddrinfo",
            side_effect=socket.gaierror,
        ),
        pytest.raises(socket.gaierror),
    ):
        public_addresses("nowhere.example", 443)
