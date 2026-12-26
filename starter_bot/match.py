"""A local duplicate match on the public practice deals: your bot (in-process or at a URL) against `random` or
`heuristic`, scored like the benchmark (points per deal more than the opponent, on the same cards).

    python -m starter_bot.match                                   # the starter strategy vs random, pairs 0:50
    python -m starter_bot.match --opponent heuristic --pairs 0:200
    python -m starter_bot.match --url http://localhost:8080        # your running server (any language)

Every deal is played twice with the teams' seats swapped; a pair's margin is the mean of both games. An illegal
answer, an error or a late answer is replaced by a random legal action and counted, as in ranked play. This is a
smoke test on your machine: official results come from the Space (practice and ranking runs on HF hardware).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import statistics
import time
import urllib.request
from typing import Callable

from .deals import practice_hands
from .opponents import OPPONENTS
from .referee import Game

CARD_LIMIT_MS, TRUMP_LIMIT_MS = 60_000, 600_000
Act = Callable[[dict], str]


def _seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big") >> 1


def play_game(act_a: Act, act_b: Act, index: int, orientation: int, faults: dict) -> int:
    """A's points minus B's points in one game; orientation 0: A sits N/S, 1: A sits E/W."""
    hands, dealer = practice_hands(index)
    g = Game(hands, dealer)
    n = 0
    while not g.done:
        seat = g.player
        side = "a" if seat % 2 == orientation else "b"
        budget = TRUMP_LIMIT_MS if g.trump is None else CARD_LIMIT_MS
        req = g.request(seat=seat, request_id=f"{index}-{orientation}-{n}", game_token=f"{index}-{orientation}-{seat}",
                        time_budget_ms=budget, rng_seed=_seed(index, orientation, n))
        legal = req["legal_actions"]
        action = legal[0]
        if len(legal) > 1:  # forced moves are played without asking, as in the benchmark
            start = time.perf_counter()
            try:
                action = (act_a if side == "a" else act_b)(req)
                late = (time.perf_counter() - start) * 1000 > budget
            except Exception:  # noqa: BLE001 - a crash is the bot's fault, like an HTTP error
                action, late = None, False
                faults[f"{side}_error"] += 1
            if late:
                faults[f"{side}_timeout"] += 1
            if action not in legal or late:
                faults[f"{side}_illegal"] += action is not None and action not in legal
                action = random.Random(_seed("fallback", index, orientation, n)).choice(legal)
        g.apply(action)
        n += 1
    a_team = orientation
    return g.points[a_team] - g.points[1 - a_team]


def play_match(act_a: Act, act_b: Act, pairs: range = range(0, 50)) -> dict:
    faults = {f"{s}_{k}": 0 for s in "ab" for k in ("illegal", "error", "timeout")}
    margins = [(play_game(act_a, act_b, i, 0, faults) + play_game(act_a, act_b, i, 1, faults)) / 2 for i in pairs]
    mean = statistics.fmean(margins)
    se = statistics.stdev(margins) / len(margins) ** 0.5 if len(margins) > 1 else float("nan")
    return {"pairs": len(margins), "margin": round(mean, 2), "ci95": [round(mean - 1.96 * se, 2), round(mean + 1.96 * se, 2)],
            "faults": faults}


def http_act(url: str, timeout_s: float = 660.0) -> Act:
    base = url.rstrip("/")

    def act(obs: dict) -> str:
        req = urllib.request.Request(base + "/v1/act", data=json.dumps(obs).encode(), method="POST",
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout_s) as r:
            return json.loads(r.read())["action"]

    return act


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m starter_bot.match", description=__doc__.splitlines()[0])
    ap.add_argument("--url", help="a running bot server (default: the starter strategy in-process)")
    ap.add_argument("--opponent", choices=sorted(OPPONENTS), default="random")
    ap.add_argument("--pairs", default="0:50", help="practice deal indices START:STOP (default 0:50)")
    args = ap.parse_args(argv)
    lo, hi = map(int, args.pairs.split(":"))
    if args.url:
        me, name = http_act(args.url), args.url
    else:
        from .strategy import act as me
        name = "starter strategy"
    res = play_match(me, OPPONENTS[args.opponent], range(lo, hi))
    print(f"{name} vs {args.opponent}: {res['margin']:+.2f} points per deal "
          f"[95% CI {res['ci95'][0]:+.2f}, {res['ci95'][1]:+.2f}] over {res['pairs']} deal pairs")
    print("faults:", json.dumps(res["faults"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
