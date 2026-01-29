from __future__ import annotations

import ipaddress
from typing import Iterable

# Named networks, not is_private alone: the refusal names the range, and Python treats NAT64,
# IPv4-translated and IPv4-compatible IPv6 as globally routable, so they must be listed.

BLOCKED_V4_NETWORKS: tuple[ipaddress.IPv4Network, ...] = tuple(
    ipaddress.ip_network(cidr) for cidr in (
        "0.0.0.0/8",
        "10.0.0.0/8",
        "100.64.0.0/10",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "172.16.0.0/12",
        "192.0.0.0/24",
        "192.0.2.0/24",
        "192.88.99.0/24",
        "192.168.0.0/16",
        "198.18.0.0/15",
        "198.51.100.0/24",
        "203.0.113.0/24",
        "224.0.0.0/4",
        "240.0.0.0/4",
        "255.255.255.255/32",
    )
)

BLOCKED_V6_NETWORKS: tuple[ipaddress.IPv6Network, ...] = tuple(
    ipaddress.ip_network(cidr) for cidr in (
        "::/128",
        "::1/128",
        "::/96",
        "::ffff:0:0/96",
        "::ffff:0:0:0/96",
        "64:ff9b::/96",
        "64:ff9b:1::/48",
        "100::/64",
        "2001::/32",
        "2001:db8::/32",
        "2002::/16",
        "fc00::/7",
        "fe80::/10",
        "ff00::/8",
    )
)


def blocked_reason(ip: str | ipaddress.IPv4Address | ipaddress.IPv6Address) -> str | None:
    try:
        addr = ipaddress.ip_address(str(ip).split("%", 1)[0])
    except ValueError:
        return f"{ip!r} is not an IP address"

    if isinstance(addr, ipaddress.IPv6Address):
        for net in BLOCKED_V6_NETWORKS:
            if addr in net:
                return f"{addr} is inside blocked IPv6 range {net}"

        for embedded in _embedded_v4(addr):
            inner = blocked_reason(embedded)
            if inner:
                return f"{addr} embeds {embedded}: {inner}"
    else:
        for net in BLOCKED_V4_NETWORKS:
            if addr in net:
                return f"{addr} is inside blocked IPv4 range {net}"

    if not addr.is_global:
        return f"{addr} is not a globally routable address"

    return None


def _embedded_v4(addr: ipaddress.IPv6Address) -> Iterable[ipaddress.IPv4Address]:
    if addr.ipv4_mapped:
        yield addr.ipv4_mapped
    if addr.sixtofour:
        yield addr.sixtofour
    if addr.teredo:
        server, client = addr.teredo
        yield server
        yield client
    if addr in ipaddress.ip_network("64:ff9b::/96"):
        yield ipaddress.IPv4Address(int(addr) & 0xFFFFFFFF)
