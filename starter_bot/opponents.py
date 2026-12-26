"""Local opponents: the benchmark's two in-process bots, ported to the standard library.

- `random_act`: `random/1`, the board's anchor (rating 0): a uniformly random legal action, seeded per request.
- `heuristic_act`: `heuristic/1` (board rating about 45): trump by hand value, push below 40, cheap discards,
  smearing points onto a partner who wins. tests/test_engine_parity.py checks it answers like the original.
"""
from __future__ import annotations

import random

from . import cards as C

_TRUMP_VALUE = (10, 7, 6, 20, 5, 15, 4, 4, 4)  # per rank A K Q J 10 9 8 7 6
_OBE_VALUE = (12, 7, 3, 0, 2, 0, 0, 0, 0)
_UNE_VALUE = (0, 0, 0, 0, 0, 2, 3, 7, 12)
_PUSH_BELOW = 40


def random_act(obs: dict) -> str:
    return random.Random(obs["rng_seed"]).choice(obs["legal_actions"])


def _trump_scores(hand: list[int]) -> dict[int, int]:
    scores = {t: sum(_TRUMP_VALUE[C.rank(c)] if C.suit(c) == t else (10 if C.rank(c) == C.ACE else 0) for c in hand)
              for t in range(4)}
    scores[C.OBE] = sum(_OBE_VALUE[C.rank(c)] for c in hand)
    scores[C.UNE] = sum(_UNE_VALUE[C.rank(c)] for c in hand)
    return scores


def _heuristic_trump(obs: dict) -> str:
    scores = _trump_scores([C.ID[c] for c in obs["hand"]])
    best = max(scores, key=lambda t: (scores[t], -t))
    if scores[best] < _PUSH_BELOW and C.PUSH in obs["legal_actions"]:
        return C.PUSH
    return C.TRUMPS[best]


def _heuristic_card(obs: dict) -> str:
    trump = C.TRUMP_INDEX[obs["trump"]]
    legal = [C.ID[a] for a in obs["legal_actions"]]
    current = obs.get("current_trick") or {"leader": obs["seat"], "cards": []}
    table = [C.ID[c] for c in current["cards"]]

    def cheap(c: int) -> tuple:
        return C.points(c, trump), C.is_trump(c, trump), C.strength(c, trump, C.suit(c))

    if not table:
        return C.NAMES[max(legal, key=lambda c: (C.strength(c, trump, C.suit(c)), -C.points(c, trump)))]
    led = C.suit(table[0])
    win_pos = C.winning_position(table, trump)
    win_strength = C.strength(table[win_pos], trump, led)
    beats = [c for c in legal if C.strength(c, trump, led) > win_strength]
    if C.seat_of(current["leader"], win_pos) == (obs["seat"] + 2) % 4:  # partner wins
        keep = [c for c in legal if c not in beats] or legal
        if len(table) == 3:
            return C.NAMES[max(keep, key=lambda c: (C.points(c, trump), -C.strength(c, trump, led)))]
        return C.NAMES[min(keep, key=cheap)]
    if beats:
        return C.NAMES[min(beats, key=lambda c: (C.is_trump(c, trump), C.strength(c, trump, led)))]
    return C.NAMES[min(legal, key=cheap)]


def heuristic_act(obs: dict) -> str:
    return _heuristic_trump(obs) if obs["decision"] == "trump" else _heuristic_card(obs)


OPPONENTS = {"random": random_act, "heuristic": heuristic_act}
