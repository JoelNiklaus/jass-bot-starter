"""Parity with the official engine (jass-engine) and the benchmark's runner, where they are installed (the
maintainers' checkout). Outside authors skip this file; test_rules.py checks the rules on fixed positions."""
import random

import pytest

from starter_bot import cards as C
from starter_bot.deals import practice_hands
from starter_bot.referee import Game

jass_engine = pytest.importorskip("jass_engine", reason="parity with the official engine needs jass-engine")


def _engine_action(name: str) -> int:
    return C.ID[name] if name in C.ID else (42 if name == "PUSH" else 36 + C.TRUMPS.index(name))


@pytest.mark.parametrize("index", range(300))
def test_legal_actions_and_points_match_the_engine(index):
    """Random play on practice deals: every legal set and the final points equal jass-engine's."""
    rng = random.Random(index)
    hands, dealer = practice_hands(index)
    mine, theirs = Game(hands, dealer), jass_engine.Game([sum(1 << c for c in h) for h in hands], dealer)
    while not mine.done:
        legal = mine.request(seat=mine.player)["legal_actions"]
        assert mine.player == theirs.player
        assert sorted(map(_engine_action, legal)) == sorted(theirs.legal_actions())
        action = rng.choice(legal)
        mine.apply(action)
        theirs.apply(_engine_action(action))
    assert theirs.is_done()
    assert list(mine.points) == list(theirs.points)


@pytest.mark.parametrize("index", range(40))
def test_requests_match_the_runners(index):
    """The referee asks the bot exactly what the benchmark's runner asks (same fields and values)."""
    observe = pytest.importorskip("jass_leaderboard.observe")
    rng = random.Random(1000 + index)
    hands, dealer = practice_hands(index)
    mine, theirs = Game(hands, dealer), jass_engine.Game([sum(1 << c for c in h) for h in hands], dealer)
    while not mine.done:
        want = observe.build_request(theirs, request_id="r", game_token="t", time_budget_ms=60000, rng_seed=7)
        got = mine.request(seat=mine.player, request_id="r", game_token="t", time_budget_ms=60000, rng_seed=7)
        assert got == want.model_dump(mode="json")
        action = rng.choice(got["legal_actions"])
        mine.apply(action)
        theirs.apply(_engine_action(action))


@pytest.mark.parametrize("index", range(60))
def test_the_heuristic_opponent_is_the_boards_heuristic_1(index):
    """The local `heuristic` opponent answers exactly like the benchmark's frozen heuristic/1."""
    bots = pytest.importorskip("jass_leaderboard.bots")
    from jass_sdk.protocol import ActRequest

    from starter_bot.opponents import heuristic_act

    rng = random.Random(5000 + index)
    hands, dealer = practice_hands(index)
    g = Game(hands, dealer)
    while not g.done:
        req = g.request(seat=g.player, rng_seed=index)
        if len(req["legal_actions"]) > 1:
            assert heuristic_act(req) == bots.heuristic_act(ActRequest.model_validate(req))
        g.apply(rng.choice(req["legal_actions"]))
