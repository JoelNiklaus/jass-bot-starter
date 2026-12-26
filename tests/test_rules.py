"""The rules the local referee and the bot use, on fixed positions (no engine needed).

test_engine_parity.py pins the same rules to the official engine where it is installed."""
import random

import pytest

from starter_bot import cards as C
from starter_bot.deals import practice_hands
from starter_bot.referee import Game


def ids(*names):
    return [C.ID[n] for n in names]


@pytest.mark.parametrize("trump", range(6))
def test_every_mode_has_157_points(trump):
    assert sum(C.points(c, trump) for c in range(36)) + C.LAST_TRICK_BONUS == 157


def test_trump_jack_and_nine_beat_the_ace():
    trick = ids("HA", "H9", "HJ", "HK")
    assert C.trick_winner(trick, leader=0, trump=C.TRUMP_INDEX["H"]) == C.seat_of(0, 2)


def test_une_ufe_six_wins():
    assert C.trick_winner(ids("DA", "D6", "D7", "SA"), leader=1, trump=C.TRUMP_INDEX["UNE"]) == C.seat_of(1, 1)


def test_must_follow_suit_but_may_always_trump():
    hand = ids("DA", "D6", "S9", "CK")
    legal = C.legal_cards(hand, ids("D10"), trump=C.TRUMP_INDEX["S"])
    assert sorted(legal) == sorted(ids("DA", "D6", "S9"))


def test_no_undertrumping_unless_only_trumps_left():
    spades = C.TRUMP_INDEX["S"]
    assert C.legal_cards(ids("S6", "CK"), ids("D10", "SA"), spades) == ids("CK")
    assert sorted(C.legal_cards(ids("S6", "S7"), ids("D10", "SA"), spades)) == sorted(ids("S6", "S7"))


def test_the_trump_jack_alone_need_not_follow():
    hand = ids("HJ", "DA", "C6")
    assert sorted(C.legal_cards(hand, ids("H6"), C.TRUMP_INDEX["H"])) == sorted(hand)


def test_practice_deals_are_the_public_dev_1_deals():
    hands, dealer = practice_hands(0)
    assert hands == [[1, 7, 13, 15, 16, 20, 27, 28, 34], [0, 5, 17, 21, 23, 24, 29, 30, 32],
                     [3, 6, 8, 9, 10, 14, 25, 33, 35], [2, 4, 11, 12, 18, 19, 22, 26, 31]]
    assert dealer == 0
    assert practice_hands(7) == ([[2, 7, 9, 21, 26, 27, 28, 32, 35], [4, 5, 14, 16, 17, 19, 22, 23, 29],
                                  [3, 6, 8, 12, 15, 20, 25, 30, 31], [0, 1, 10, 11, 13, 18, 24, 33, 34]], 3)


def test_a_game_ends_after_36_cards_with_157_points():
    rng = random.Random(1)
    hands, dealer = practice_hands(3)
    g = Game(hands, dealer)
    while not g.done:
        g.apply(rng.choice(g.request(seat=g.player)["legal_actions"]))
    assert sum(g.points) == 157
