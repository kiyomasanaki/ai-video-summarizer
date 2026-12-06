"""Reject URLs that would make the server reach its own network (SSRF guard).

Only http and https are accepted, and every address the host resolves to must
be publicly routable. Resolution failures are refused (fail closed).
"""

import ipaddress
import socket
from typing import Iterable, List
from urllib.parse import urlsplit


class UnsafeURLError(ValueError):
    """Raised when a URL is not allowed to be fetched by the server."""


def _resolve(host: str) -> List[str]:
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    return [info[4][0] for info in infos]


def _is_public(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
    except ValueError:
        return False
    # IPv4-mapped IPv6 (::ffff:127.0.0.1) must be judged as IPv4.
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return not (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
        or not ip.is_global
    )


def check_public_url(url: str) -> str:
    """Return the URL unchanged if it is safe to fetch, else raise UnsafeURLError."""
    if not isinstance(url, str) or not url.strip():
        raise UnsafeURLError("URL vide.")
    url = url.strip()
    parts = urlsplit(url)
    if parts.scheme.lower() not in ("http", "https"):
        raise UnsafeURLError("Seuls les liens http et https sont acceptés.")
    host = parts.hostname
    if not host:
        raise UnsafeURLError("Lien invalide : hôte manquant.")

    try:
        addresses: Iterable[str] = _resolve(host)
    except (socket.gaierror, UnicodeError, OSError):
        raise UnsafeURLError("Impossible de trouver ce site.")

    addresses = list(addresses)
    if not addresses:
        raise UnsafeURLError("Impossible de trouver ce site.")
    for address in addresses:
        if not _is_public(address):
            raise UnsafeURLError("Ce lien pointe vers une adresse interne, il est refusé.")
    return url
