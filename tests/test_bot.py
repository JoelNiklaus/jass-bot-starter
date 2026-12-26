"""The starter bot: always legal, a bit better than random, and served over the benchmark's HTTP protocol."""
import http.client
import json
import random
import threading

import pytest

from starter_bot import strategy
from starter_bot.deals import practice_hands
from starter_bot.match import play_match
from starter_bot.opponents import heuristic_act, random_act
from starter_bot.referee import Game
from starter_bot.server import MAX_BODY_BYTES, make_server


def _requests(n_games: int):
    """Every request of `n_games` randomly played practice games (all six modes and pushes occur)."""
    for index in range(n_games):
        rng = random.Random(index)
        hands, dealer = practice_hands(index)
        g = Game(hands, dealer)
        while not g.done:
            req = g.request(seat=g.player, rng_seed=index)
            yield req
            g.apply(rng.choice(req["legal_actions"]))


def test_every_answer_is_legal():
    modes = set()
    for req in _requests(60):
        assert strategy.act(req) in req["legal_actions"]
        modes.add(req["trump"])
    assert modes >= {"D", "H", "S", "C", "OBE", "UNE"}


def _trump_request(hand, pushed=False):
    return {"decision": "trump", "seat": 0, "dealer": 1, "forehand": 0, "pushed": pushed, "hand": hand,
            "tricks": [], "current_trick": None, "trump": None,
            "legal_actions": ["D", "H", "S", "C", "OBE", "UNE"] + ([] if pushed else ["PUSH"])}


def test_a_strong_suit_becomes_trump():
    assert strategy.act(_trump_request(["HJ", "H9", "HA", "HK", "H7", "DA", "S6", "C7", "C8"])) == "H"


def test_aces_call_obe_abe_and_sixes_une_ufe():
    assert strategy.act(_trump_request(["DA", "HA", "SA", "CA", "DK", "HK", "S10", "C7", "D6"])) == "OBE"
    assert strategy.act(_trump_request(["D6", "H6", "S6", "C6", "D7", "H7", "S9", "CA", "DK"])) == "UNE"


def test_a_weak_hand_pushes_and_the_partner_must_choose():
    weak = ["D7", "H8", "S7", "C8", "D8", "HQ", "S10", "C7", "DQ"]
    assert strategy.act(_trump_request(weak)) == "PUSH"
    assert strategy.act(_trump_request(weak, pushed=True)) != "PUSH"


def _card_request(hand, trick, leader, trump, seat):
    from starter_bot import cards as C

    legal = [C.NAMES[c] for c in C.legal_cards([C.ID[h] for h in hand], [C.ID[t] for t in trick], C.TRUMP_INDEX[trump])]
    return {"decision": "card", "seat": seat, "hand": hand, "trump": trump, "tricks": [],
            "current_trick": {"leader": leader, "cards": trick}, "legal_actions": legal}


def test_takes_a_trick_with_the_cheapest_winning_card():
    # seat 1 plays second after seat 2 led D10 (play passes p -> p+3): DA and DK both win, DK is cheaper
    req = _card_request(["DA", "DK", "D6", "S7"], ["D10"], leader=2, trump="H", seat=1)
    assert strategy.act(req) == "DK"


def test_gives_points_to_a_partner_who_has_won_the_trick():
    # seat 0 plays last after seat 3 led (order 3, 2, 1, 0); its partner (seat 2) won with the ace of hearts and
    # nobody trumped: smear the ten
    req = _card_request(["H10", "H6", "S7"], ["H7", "HA", "H8"], leader=3, trump="S", seat=0)
    assert strategy.act(req) == "H10"


def test_beats_random_in_a_local_duplicate_match():
    result = play_match(strategy.act, random_act, pairs=range(0, 40))
    assert result["pairs"] == 40
    assert result["margin"] > 10  # points per deal more than random, on the same cards


def test_a_match_is_reproducible():
    a = play_match(strategy.act, heuristic_act, pairs=range(100, 110))
    b = play_match(strategy.act, heuristic_act, pairs=range(100, 110))
    assert a == b


@pytest.fixture
def server():
    srv = make_server("127.0.0.1", 0, name="jass-bot-starter", version="test")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def _call(port, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    c.request(method, path, body=body, headers={"Content-Type": "application/json"})
    r = c.getresponse()
    data = r.read()
    c.close()
    return r.status, data


def test_info_and_healthz(server):
    status, data = _call(server, "GET", "/v1/info")
    info = json.loads(data)
    assert status == 200
    assert info["name"] == "jass-bot-starter" and info["protocols"] == ["jass-arena/1"]
    assert info["rulesets"] == ["schieber-dup/1"] and info["deterministic"] is True and info["max_concurrency"] >= 1
    assert _call(server, "GET", "/healthz")[0] == 200


def test_act_answers_a_legal_action_and_ignores_unknown_fields(server):
    req = next(_requests(1))
    status, data = _call(server, "POST", "/v1/act", json.dumps({**req, "x_future": {"a": 1}}))
    assert status == 200
    assert json.loads(data)["action"] in req["legal_actions"]


def test_bad_requests_get_an_error_not_a_crash(server):
    assert _call(server, "POST", "/v1/act", b"{not json")[0] == 400
    assert _call(server, "POST", "/v1/act", b"x" * (MAX_BODY_BYTES + 1))[0] == 413
    assert _call(server, "GET", "/nope")[0] == 404
    assert _call(server, "GET", "/v1/info")[0] == 200  # still serving


def test_the_leaderboards_conformance_kit_passes():
    """The kit the Space runs on every submitted image (`jass-sdk check`), here against the bot in this process."""
    check = pytest.importorskip("jass_sdk.check", reason="pip install -e '.[dev]' installs jass-sdk")
    server = make_server("127.0.0.1", 0, name="jass-bot-starter", version="test")
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        report = check.run_check(check.http_transport(f"http://127.0.0.1:{server.server_address[1]}"))
    finally:
        server.shutdown()
    assert report["ok"], {k: v for k, v in report["checks"].items() if not v["ok"]}
