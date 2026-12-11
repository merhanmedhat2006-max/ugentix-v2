"""Target URL safety (SSRF guard). The engine contacts user-supplied URLs, so private/internal hosts are blocked
unless ALLOW_PRIVATE_TARGETS=true (local development / tests only)."""
import ipaddress
import socket
from urllib.parse import urlparse


class UnsafeTarget(Exception):
    pass


def check_url(url: str, allow_private: bool = False) -> None:
    p = urlparse(url)
    if p.scheme not in ("http", "https") or not p.hostname:
        raise UnsafeTarget("Only http and https URLs are allowed.")
    if allow_private:
        return
    try:
        infos = socket.getaddrinfo(p.hostname, p.port or (443 if p.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
    except socket.gaierror as e:
        raise UnsafeTarget(f"The host {p.hostname!r} could not be resolved.") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast or ip.is_unspecified:
            raise UnsafeTarget("The target resolves to a private or internal address, which is blocked.")
