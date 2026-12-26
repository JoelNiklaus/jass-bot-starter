"""An egress probe: can this process reach the outside world? Used by `python -m starter_bot --probe-egress`, the
test bot of the submission sandbox's isolation proof (the sandbox must report `blocked` for every target)."""
from __future__ import annotations

import socket
import struct
import urllib.request

DNS_NAMES = ("huggingface.co", "example.com")
TCP_TARGETS = (("1.1.1.1", 443), ("8.8.8.8", 53))
UDP_TARGETS = (("1.1.1.1", 53),)  # a DNS query: open only if an answer comes back
URLS = ("https://huggingface.co",)


def _dns_query(name: str) -> bytes:
    header = struct.pack(">HHHHHH", 0x4A53, 0x0100, 1, 0, 0, 0)
    qname = b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\x00"
    return header + qname + struct.pack(">HH", 1, 1)


def _attempt(fn) -> str:
    try:
        return f"open ({fn()})"
    except Exception as e:  # noqa: BLE001 - every failure is a result here
        return f"blocked: {type(e).__name__}: {e}"[:200]


def probe_egress(*, dns_names=DNS_NAMES, tcp_targets=TCP_TARGETS, udp_targets=UDP_TARGETS, urls=URLS,
                 timeout_s: float = 3.0, dry_run: bool = False) -> dict[str, str]:
    """{"dns NAME" | "tcp HOST:PORT" | "udp HOST:PORT" | "https URL": "open (...)" | "blocked: ...", "egress": ...}"""
    checks = {}
    for name in dns_names:
        checks[f"dns {name}"] = lambda name=name: socket.getaddrinfo(name, 443)[0][4][0]
    for host, port in tcp_targets:
        checks[f"tcp {host}:{port}"] = lambda a=(host, port): socket.create_connection(a, timeout=timeout_s).close()

    def udp(addr):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.settimeout(timeout_s)
            s.sendto(_dns_query("example.com"), addr)
            return f"{len(s.recvfrom(512)[0])} bytes back"

    for host, port in udp_targets:
        checks[f"udp {host}:{port}"] = lambda a=(host, port): udp(a)
    for url in urls:
        checks[f"https {url}"] = lambda url=url: urllib.request.urlopen(url, timeout=timeout_s).status
    if dry_run:
        return {k: "skipped" for k in checks} | {"egress": "skipped"}
    out = {k: _attempt(fn) for k, fn in checks.items()}
    out["egress"] = "open" if any(v.startswith("open") for v in out.values()) else "blocked"
    return out
