"""`python -m starter_bot [--host 0.0.0.0] [--port 8080] [--probe-egress]`: serve the starter bot.

--probe-egress: before serving, try to reach the internet (DNS, TCP, UDP, HTTPS) and report the result on stdout,
at GET /v1/egress (probed again on each call) and in every answer's `info` (the submission sandbox's test bot).
"""
from __future__ import annotations

import argparse
import json
import os

from . import __version__
from .server import make_server


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m starter_bot", description=__doc__.splitlines()[0])
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8080")))
    ap.add_argument("--probe-egress", action="store_true", help="report whether this container can reach the internet")
    args = ap.parse_args(argv)
    extra_info = extra_get = None
    name = "jass-bot-starter"
    if args.probe_egress:
        from .probe import probe_egress

        first = probe_egress()
        print("EGRESS " + json.dumps(first), flush=True)
        summary = {"egress": first["egress"]}
        extra_info, extra_get, name = (lambda: summary), {"/v1/egress": probe_egress}, "jass-bot-starter-egress-probe"
    srv = make_server(args.host, args.port, name=name, version=__version__, extra_info=extra_info, extra_get=extra_get)
    print(f"{name} {__version__} listening on {args.host}:{args.port}", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
