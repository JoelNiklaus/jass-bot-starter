"""The starter bot's strategy: a few readable rules, deterministic, always legal. Replace `act` with your own.

`act(obs)` gets the request body of `POST /v1/act` (a dict, see README) and returns one of `obs["legal_actions"]`.
Forced moves never reach the bot (the runner plays a single legal card itself), so every request is a choice.

Trump: score each of the six modes for the hand, take the best; as forehand, push to the partner when even the
best is weak. Cards: take a trick with the cheapest card that wins it, smear points onto a partner who has won,
lead a card nobody can beat (by counting the cards already played), otherwise throw the cheapest card.
"""
from __future__ import annotations

from . import cards as C

# Trump hand score: per card of the trump suit, by rank (A K Q J 10 9 8 7 6); every other ace adds OFF_ACE.
TRUMP_WEIGHT = (11, 7, 6, 22, 5, 16, 4, 4, 4)
OFF_ACE = 8
OBE_WEIGHT = (12, 7, 4, 0, 2, 0, 0, 0, 0)  # Obe-abe: high cards win
UNE_WEIGHT = (0, 0, 0, 0, 0, 2, 4, 7, 12)  # Une-ufe: low cards win
PUSH_BELOW = 45


def act(obs: dict) -> str:
    action = choose_trump(obs) if obs["decision"] == "trump" else choose_card(obs)
    return action if action in obs["legal_actions"] else obs["legal_actions"][0]  # never answer an illegal action


def mode_scores(hand: list[int]) -> dict[int, int]:
    scores = {}
    for t in range(4):
        scores[t] = sum(TRUMP_WEIGHT[C.rank(c)] if C.suit(c) == t else OFF_ACE * (C.rank(c) == C.ACE) for c in hand)
    scores[C.OBE] = sum(OBE_WEIGHT[C.rank(c)] for c in hand)
    scores[C.UNE] = sum(UNE_WEIGHT[C.rank(c)] for c in hand)
    return scores


def choose_trump(obs: dict) -> str:
    scores = mode_scores([C.ID[c] for c in obs["hand"]])
    best = max(scores, key=lambda t: (scores[t], -t))
    if scores[best] < PUSH_BELOW and C.PUSH in obs["legal_actions"]:
        return C.PUSH
    return C.TRUMPS[best]


def _played(obs: dict) -> set[int]:
    cards = [c for t in obs.get("tricks", []) for c in t["cards"]] + list((obs.get("current_trick") or {}).get("cards", []))
    return {C.ID[c] for c in cards}


def _unbeatable(card: int, trump: int, gone: set[int], mine: set[int]) -> bool:
    """Nobody else can beat `card` when it is led: every stronger card is played or in my hand, and (unless it
    is a trump) no trump game, or every trump is gone."""
    s = C.suit(card)
    stronger = [c for c in range(36) if C.suit(c) == s and C.strength(c, trump, s) > C.strength(card, trump, s)]
    if any(c not in gone and c not in mine for c in stronger):
        return False
    if trump < 4 and s != trump:
        return all(c in gone or c in mine for c in range(36) if C.suit(c) == trump)
    return True


def choose_card(obs: dict) -> str:
    trump = C.TRUMP_INDEX[obs["trump"]]
    legal = [C.ID[a] for a in obs["legal_actions"]]
    current = obs.get("current_trick") or {"leader": obs["seat"], "cards": []}
    table = [C.ID[c] for c in current["cards"]]

    def cheap(c: int) -> tuple:  # give away few points, keep trumps and strong cards
        return C.is_trump(c, trump), C.points(c, trump), C.strength(c, trump, C.suit(c))

    if not table:  # leading: a sure winner with the most points, else the cheapest card
        mine = {C.ID[c] for c in obs["hand"]}
        sure = [c for c in legal if _unbeatable(c, trump, _played(obs), mine)]
        if sure:
            return C.NAMES[max(sure, key=lambda c: (C.points(c, trump), -C.is_trump(c, trump)))]
        return C.NAMES[min(legal, key=cheap)]

    led = C.suit(table[0])
    win_pos = C.winning_position(table, trump)
    to_beat = C.strength(table[win_pos], trump, led)
    beats = [c for c in legal if C.strength(c, trump, led) > to_beat]
    partner_wins = C.seat_of(current["leader"], win_pos) == (obs["seat"] + 2) % 4
    if partner_wins:
        keep = [c for c in legal if c not in beats] or legal
        if len(table) == 3:  # last to play and the partner has the trick: smear the most points
            return C.NAMES[max(keep, key=lambda c: (C.points(c, trump), -C.is_trump(c, trump)))]
        return C.NAMES[min(keep, key=cheap)]
    if beats:
        return C.NAMES[min(beats, key=lambda c: (C.is_trump(c, trump), C.points(c, trump), C.strength(c, trump, led)))]
    return C.NAMES[min(legal, key=cheap)]
