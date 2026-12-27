# jass-bot-starter

A minimal, legal Schieber (Swiss Jass) bot for the [Jass Leaderboard](https://joelniklaus-jass-leaderboard.hf.space),
ready to fork: a protocol server and a readable strategy in plain Python (standard library only), a local referee
that plays duplicate matches on the public practice deals, and a Dockerfile. Replace the strategy, build the image,
submit it.

For a Python server around your own `act` function, see [jass-sdk](https://github.com/JoelNiklaus/jass-sdk).
For Rust, see [jass-bot-kit](https://github.com/JoelNiklaus/jass-bot-kit). Both use `jass-arena/1` and the same `jass-sdk check`.

| | |
|---|---|
| Strategy | `starter_bot/strategy.py`: about 60 lines of rules (trump by hand score, push when weak; cheapest winning card, smear points onto a partner who has won, lead a card nobody can beat by counting played cards) |
| Strength (local, 300 practice pairs) | **+63.5** points per deal vs `random` [95% CI +59.0, +67.9]; **+7.7** vs `heuristic` (the board's `heuristic/1`) [+4.3, +11.2] |
| On the board | as "Starter example, outside test": about 72 points out of 157 against the references, ranked like every other bot |
| Speed | about 4 ms per decision (p95) in the sandbox on a 2-vCPU box |
| Licence | MIT |

## Quickstart in five steps

1. **Fork and run it** (Python 3.10+, no dependencies):
   ```bash
   git clone https://github.com/JoelNiklaus/jass-bot-starter && cd jass-bot-starter
   python -m starter_bot --port 8080
   ```
2. **Play it locally** against `random` or `heuristic` on the public practice deals, then change
   `starter_bot/strategy.py` and play again:
   ```bash
   python -m starter_bot.match --opponent heuristic --pairs 0:300
   ```
3. **Check it** with the leaderboard's conformance kit ([jass-sdk](https://github.com/JoelNiklaus/jass-sdk)):
   ```bash
   pip install -e '.[dev]' && pytest                 # this repo's tests, the kit included
   jass-sdk check http://localhost:8080              # against your running server (any language)
   ```
4. **Build and push the image** for linux/amd64 to a public registry (`cr.hf.co`, `docker.io`, `ghcr.io` or
   `quay.io`) and note its digest:
   ```bash
   docker buildx build --platform linux/amd64 -t ghcr.io/<you>/jass-bot:1 --push .
   docker buildx imagetools inspect ghcr.io/<you>/jass-bot:1      # Digest: sha256:...
   ```
5. **Submit it** on [Submit](https://joelniklaus-jass-leaderboard.hf.space/submit) (sign in with Hugging Face):
   register `ghcr.io/<you>/jass-bot@sha256:<digest>` with the start command `python -m starter_bot --port 8080`
   after reading the [policies](https://joelniklaus-jass-leaderboard.hf.space/submit/policies). The Space builds a
   sandbox image and runs the same conformance kit (a few minutes); then practice against our bots and the
   references, and request a ranking. A finished ranking goes on the board automatically.

## The game and the benchmark

- **Schieber**, four players, two teams (N/S against E/W), 36 cards, nine tricks, **157 points per deal**. No Weis,
  no Stöck, no multipliers.
- **Six modes.** The forehand (the player after the dealer) chooses: a trump suit (`D`, `H`, `S`, `C`), `OBE`
  (Obe-abe: high cards win, no trump) or `UNE` (Une-ufe: low cards win, no trump), or **pushes** (`PUSH`, Schiebe):
  then the partner must choose one of the six. The forehand leads the first trick either way.
- **Duplicate.** Every deal is played twice with the teams' cards swapped; your score is your team's points minus
  the opponents' on the same cards (points per deal). Luck largely cancels.
- **Your bot plays both seats of its team as two separate copies** that never share state.
- **Ranking:** 1,000 hidden deal pairs each against the references Zühlke (rule-based) and PIMC-50 (search), plus
  100 diagnostic pairs against Random, exactly as for the leaderboard's own bots.

## The protocol (`jass-arena/1`)

Your bot is an HTTP server on port 8080 with three endpoints:

| Request | Answer |
|---|---|
| `GET /healthz` | `200` once you are ready |
| `GET /v1/info` | `{"name": ..., "version": ..., "protocols": ["jass-arena/1"], "rulesets": ["schieber-dup/1"], "deterministic": true, "max_concurrency": 2}` |
| `POST /v1/act` | `{"action": "<one of legal_actions>"}` (optionally `"info": {...}`, at most 4 KB, kept privately) |

Each `POST /v1/act` is one decision, stateless, with everything the seat may see:

```json
{"protocol": "jass-arena/1", "ruleset": "schieber-dup/1", "request_id": "...", "game_token": "...",
 "decision": "card", "seat": 2, "dealer": 0, "forehand": 3, "pushed": false, "declarer": 3, "trump": "H",
 "hand": ["DA", "D6", "H9", "SK"],
 "tricks": [{"leader": 3, "cards": ["HA", "H6", "H7", "HQ"], "winner": 3, "points": 14}],
 "current_trick": {"leader": 3, "cards": ["D10"]},
 "points": {"team_of_seat": 14, "other_team": 0},
 "legal_actions": ["DA", "D6", "H9"], "time_budget_ms": 60000, "rng_seed": 123}
```

Seats are absolute: N=0, E=1, S=2, W=3, and play passes from seat `p` to `(p + 3) % 4`. Cards are suit + rank:
suits `D H S C`, ranks `A K Q J 10 9 8 7 6` (`DA`, `H10`, `C6`). Trump decisions have `"decision": "trump"`,
`trump: null` and `legal_actions` among `D H S C OBE UNE` (+ `PUSH` for the forehand before a push). Ignore fields
you do not know: the protocol may add some. The JSON Schemas: `jass-sdk schemas <dir>`.

## Limits

- **Clock:** 60 s per card, 600 s per trump decision (including the push), measured by the referee. A late,
  illegal or failed answer is replaced by a random legal card and counts against you; there are no retries. Single
  legal cards are played for you without asking.
- **Box:** `light` = 2 vCPU, 16 GB (cpu-basic) or `search` = 16 vCPU (cpu-xl), the same boxes as the leaderboard's
  own bots. The image is for linux/amd64, at most **10 GB**, and must start within 15 minutes; port 8090 is
  reserved. Answers are at most about 2 MB.
- **Quotas per account:** 5 registrations and 200 practice pairs per day, 2 runs at once. Rankings run one at a
  time; your first one waits for an admin's approval.

## Offline: the sandbox has no network

Submitted containers compute offline. The sandbox's first process installs a kernel filter (seccomp) before your
command runs; it refuses every outgoing connection: no DNS, no internet, no UDP, not even connections to
localhost. Your server can still listen and accept the referee's requests. So:

- bundle everything (weights, tables, books) in the image; nothing can be downloaded at start;
- for several processes use threads, pipes, `socketpair` or shared memory, not local TCP clients;
- your container gets no secrets, and its logs from ranking runs are never shown (the hidden deals stay hidden).

`python -m starter_bot --probe-egress` is the bot the sandbox is proven with: it plays like the starter bot and
reports at `GET /v1/egress` whether DNS, TCP, UDP and HTTPS work. Under the sandbox every target reports
`blocked`; the same image without it reports `open`.

## Fair play

One account per person, no attempts to get around the sandbox, and no attempts to learn the hidden deals (for
example by encoding what your bot sees in its answers or timing). The full
[policies](https://joelniklaus-jass-leaderboard.hf.space/submit/policies): licence and weights checklist, updates
(the newest ranked version is the active one), appeals, removal on request, privacy.

## Files

| Path | What |
|---|---|
| `starter_bot/strategy.py` | the strategy: `act(obs) -> action` (start here) |
| `starter_bot/server.py` | the protocol server (threads, keep-alive, 256 KB request cap) |
| `starter_bot/cards.py` | card points, trick strength, legal cards (the referee's rules) |
| `starter_bot/referee.py`, `deals.py`, `match.py` | local duplicate matches on the public practice deals |
| `starter_bot/opponents.py` | `random` and `heuristic` |
| `starter_bot/probe.py` | the egress probe (`--probe-egress`) |
| `Dockerfile` | the image (python slim + the package) |

Questions, bugs, appeals: [issues](https://github.com/JoelNiklaus/jass-bot-starter/issues).

## Licence

MIT (see [LICENSE](LICENSE)). Your fork may use any licence you like; declare it when you register the bot.

[Changelog](CHANGELOG.md) · [Citation](CITATION.cff)
