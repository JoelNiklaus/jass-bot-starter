"""Cards, card points, trick strength and legal cards of Schieber (the benchmark's rules, `schieber-dup/1`).

Card ids follow the protocol and jass-engine: id = 9 * suit + rank, suits D H S C, ranks A K Q J 10 9 8 7 6
("DA" = 0, "H10" = 13, "C6" = 35). Trump index 0-3 = the suit D H S C, 4 = Obe-abe (high wins, no trump),
5 = Une-ufe (low wins, no trump). Seats N=0 E=1 S=2 W=3; play passes from seat p to (p + 3) % 4.

The official rules live in jass-engine; tests/test_engine_parity.py checks this module against it.
"""
from __future__ import annotations

SUITS = ("D", "H", "S", "C")
RANKS = ("A", "K", "Q", "J", "10", "9", "8", "7", "6")
NAMES = tuple(s + r for s in SUITS for r in RANKS)
ID = {name: i for i, name in enumerate(NAMES)}
TRUMPS = ("D", "H", "S", "C", "OBE", "UNE")
TRUMP_INDEX = {t: i for i, t in enumerate(TRUMPS)}
PUSH = "PUSH"
OBE, UNE = 4, 5
ACE, KING, QUEEN, JACK, TEN, NINE, EIGHT, SEVEN, SIX = range(9)
LAST_TRICK_BONUS = 5

_PLAIN_POINTS = (11, 4, 3, 2, 10, 0, 0, 0, 0)  # A K Q J 10 9 8 7 6, a suit that is not trump
_TRUMP_ORDER = (SIX, SEVEN, EIGHT, TEN, QUEEN, KING, ACE, NINE, JACK)  # weakest -> strongest trump
_TRUMP_STRENGTH = {r: s for s, r in enumerate(_TRUMP_ORDER)}


def suit(card: int) -> int:
    return card // 9


def rank(card: int) -> int:
    return card % 9


def is_trump(card: int, trump: int) -> bool:
    return trump < 4 and suit(card) == trump


def points(card: int, trump: int) -> int:
    """Trump suit: jack 20, nine 14. Obe-abe: eights 8. Une-ufe: sixes 11, eights 8, aces 0."""
    r = rank(card)
    if is_trump(card, trump):
        return {JACK: 20, NINE: 14}.get(r, _PLAIN_POINTS[r])
    if trump == OBE and r == EIGHT:
        return 8
    if trump == UNE:
        return {ACE: 0, SIX: 11, EIGHT: 8}.get(r, _PLAIN_POINTS[r])
    return _PLAIN_POINTS[r]


def strength(card: int, trump: int, led_suit: int) -> int:
    """Comparable strength in a trick led with `led_suit`; 0 for a card that cannot win (off-suit, not trump)."""
    if is_trump(card, trump):
        return 100 + _TRUMP_STRENGTH[rank(card)]
    if suit(card) != led_suit:
        return 0
    return 1 + rank(card) if trump == UNE else 9 - rank(card)


def winning_position(cards: list[int], trump: int) -> int:
    """Index (in play order) of the card that wins the (partial) trick so far."""
    led = suit(cards[0])
    return max(range(len(cards)), key=lambda i: strength(cards[i], trump, led))


def seat_of(leader: int, position: int) -> int:
    """The seat that plays the `position`-th card of a trick led by `leader`."""
    return (leader + 3 * position) % 4


def trick_winner(cards: list[int], leader: int, trump: int) -> int:
    return seat_of(leader, winning_position(cards, trump))


def legal_cards(hand: list[int], trick: list[int], trump: int) -> list[int]:
    """The cards `hand` may play on `trick` (cards already played, in order).

    Follow the led suit if you can. In a trump game you may always play a trump instead, but not a lower
    trump than one already in the trick (no undertrumping) unless you hold nothing but trumps; and if trump
    is led, the trump jack (Puur) alone never has to follow.
    """
    if not trick:
        return list(hand)
    led = suit(trick[0])
    follow = [c for c in hand if suit(c) == led]
    if trump >= 4:  # Obe-abe, Une-ufe: follow suit, else anything
        return follow or list(hand)
    if led == trump:
        if not follow or follow == [9 * trump + JACK]:
            return list(hand)
        return follow
    trumps = [c for c in hand if is_trump(c, trump)]
    candidates = follow + trumps if follow else list(hand)
    best_trump = max((strength(c, trump, led) for c in trick if is_trump(c, trump)), default=0)
    if best_trump and len(trumps) < len(hand):
        candidates = [c for c in candidates if not is_trump(c, trump) or strength(c, trump, led) > best_trump]
    return candidates or list(hand)
