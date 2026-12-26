"""The egress probe (`python -m starter_bot --probe-egress`): the isolation proof's test bot. It plays like the
starter bot and reports whether DNS, TCP, UDP and HTTPS work from inside its container."""
import socket

from starter_bot.probe import probe_egress


def test_reports_open_when_a_target_is_reachable():
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    port = srv.getsockname()[1]
    res = probe_egress(tcp_targets=[("127.0.0.1", port)], udp_targets=[], dns_names=[], urls=[], timeout_s=2)
    srv.close()
    assert res[f"tcp 127.0.0.1:{port}"].startswith("open")
    assert res["egress"] == "open"


def test_reports_blocked_with_the_reason_when_nothing_is_reachable():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    closed_port = s.getsockname()[1]
    s.close()
    res = probe_egress(tcp_targets=[("127.0.0.1", closed_port)], udp_targets=[], dns_names=["nonexistent.invalid"],
                       urls=[], timeout_s=2)
    assert res[f"tcp 127.0.0.1:{closed_port}"].startswith("blocked")
    assert res["dns nonexistent.invalid"].startswith("blocked")
    assert res["egress"] == "blocked"


def test_default_targets_cover_dns_tcp_udp_and_https():
    res = probe_egress(timeout_s=0.01, dry_run=True)
    kinds = {k.split()[0] for k in res if k != "egress"}
    assert kinds == {"dns", "tcp", "udp", "https"}
