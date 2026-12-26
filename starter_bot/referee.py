"""A local referee: one Schieber game and the protocol request (`POST /v1/act` body) for the seat to act, exactly
as the benchmark's runner sends it (tests/test_engine_parity.py compares both where jass-engine is installed)."""
from __future__ import annotations

from . import cards as C

PROTOCOL = "jass-arena/1"
RULESET = "schieber-dup/1"


class Game:
    def __init__(self, hands: list[list[int]], dealer: int):
        self.hands = [sorted(h) for h in hands]
        self.dealer = dealer
        self.forehand = (dealer + 3) % 4  # chooses trump (or pushes) and leads the first trick
        self.player = self.forehand
        self.trump: int | None = None
        self.pushed = False
        self.declarer: int | None = None
        self.tricks: list[dict] = []  # {leader, cards, winner, points}
        self.leader = self.forehand
        self.trick: list[int] = []
        self.points = [0, 0]  # N/S, E/W

    @property
    def done(self) -> bool:
        return len(self.tricks) == 9

    def legal_actions(self) -> list[str]:
        if self.trump is None:
            return list(C.TRUMPS) + ([] if self.pushed else [C.PUSH])
        return [C.NAMES[c] for c in sorted(C.legal_cards(self.hands[self.player], self.trick, self.trump))]

    def request(self, seat: int, *, request_id: str = "local", game_token: str = "local", time_budget_ms: int = 60_000,
                rng_seed: int = 0) -> dict:
        """What the seat to act is asked: its hand, the public history, the legal actions and its time budget."""
        assert seat == self.player and not self.done
        team = seat % 2
        return {
            "protocol": PROTOCOL, "ruleset": RULESET, "request_id": request_id, "game_token": game_token,
            "decision": "trump" if self.trump is None else "card", "seat": seat, "dealer": self.dealer,
            "forehand": self.forehand, "pushed": self.pushed, "declarer": self.declarer,
            "trump": None if self.trump is None else C.TRUMPS[self.trump],
            "hand": [C.NAMES[c] for c in self.hands[seat]],
            "tricks": [{**t, "cards": [C.NAMES[c] for c in t["cards"]]} for t in self.tricks],
            "current_trick": None if self.trump is None else {"leader": self.leader,
                                                               "cards": [C.NAMES[c] for c in self.trick]},
            "points": {"team_of_seat": self.points[team], "other_team": self.points[1 - team]},
            "legal_actions": self.legal_actions(), "time_budget_ms": time_budget_ms, "rng_seed": rng_seed,
        }

    def apply(self, action: str) -> None:
        if action not in self.legal_actions():
            raise ValueError(f"illegal action {action!r} for seat {self.player}")
        if self.trump is None:
            if action == C.PUSH:
                self.pushed, self.player = True, (self.forehand + 2) % 4
            else:
                self.trump, self.declarer, self.player = C.TRUMP_INDEX[action], self.player, self.forehand
            return
        card = C.ID[action]
        self.hands[self.player].remove(card)
        self.trick.append(card)
        if len(self.trick) < 4:
            self.player = (self.player + 3) % 4
            return
        winner = C.trick_winner(self.trick, self.leader, self.trump)
        pts = sum(C.points(c, self.trump) for c in self.trick) + (C.LAST_TRICK_BONUS if len(self.tricks) == 8 else 0)
        self.tricks.append({"leader": self.leader, "cards": self.trick, "winner": winner, "points": pts})
        self.points[winner % 2] += pts
        self.leader = self.player = winner
        self.trick = []
