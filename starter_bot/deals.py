"""The benchmark's public practice deals (deal set `dev-1`, algorithm `dealgen/1`), so a local match plays the same
cards as practice matches on the Space.

SHA-256 in counter mode over (seed, set name, index) feeds a Fisher-Yates shuffle of the 36 card ids; cards 0-8
go to N, 9-17 to E, 18-26 to S, 27-35 to W. The dealer of deal i is i % 4. Ranked matches use the same algorithm
with a secret seed (the hidden set `test-1`).
"""
from __future__ import annotations

import hashlib

DEALGEN = "dealgen/1"
PRACTICE_SET = "dev-1"
PRACTICE_SEED = "jass-leaderboard dev-1 public practice seed"


class _Stream:
    def __init__(self, key: bytes):
        self.key, self.counter, self.buf = key, 0, b""

    def u32(self) -> int:
        if len(self.buf) < 4:
            self.buf += hashlib.sha256(self.key + self.counter.to_bytes(8, "big")).digest()
            self.counter += 1
        v, self.buf = int.from_bytes(self.buf[:4], "big"), self.buf[4:]
        return v

    def below(self, n: int) -> int:
        limit = (1 << 32) - (1 << 32) % n  # rejection sampling: no modulo bias
        while True:
            v = self.u32()
            if v < limit:
                return v % n


def practice_hands(index: int, seed: str = PRACTICE_SEED, name: str = PRACTICE_SET) -> tuple[list[list[int]], int]:
    """(the four hands as sorted card ids, the dealer) of practice deal `index`."""
    stream = _Stream(f"{DEALGEN}|{seed}|{name}|{index}|".encode())
    cards = list(range(36))
    for i in range(35, 0, -1):
        j = stream.below(i + 1)
        cards[i], cards[j] = cards[j], cards[i]
    return [sorted(cards[9 * s: 9 * s + 9]) for s in range(4)], index % 4
