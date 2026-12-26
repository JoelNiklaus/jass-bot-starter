# jass-bot-starter

A minimal, legal Schieber (Swiss Jass) bot for the [Jass Leaderboard](https://joelniklaus-jass-leaderboard.hf.space):
the protocol server and a readable strategy in plain Python (standard library only), a local referee that plays
duplicate matches on the public practice deals, and a Dockerfile. Fork it, replace the strategy, submit the image.

| | |
|---|---|
| Strategy | `starter_bot/strategy.py`: about 60 lines of rules (trump by hand score, push when weak; cheapest winning card, smear points onto a partner who has won, lead a card nobody can beat by counting played cards) |
| Strength (local, 300 practice pairs) | **+63.5** points per deal vs `random` [95% CI +59.0, +67.9]; **+7.7** vs `heuristic` (the board's `heuristic/1`) [+4.3, +11.2] |
| Speed | about 4 ms per decision (p95) in the sandbox on HF cpu-basic |
| Licence | MIT |

## The game and the benchmark

- **Schieber**, four players, two teams (N/S against E/W), 36 cards, nine tricks, **157 points per deal**. No Weis,
  no Stöck, no multipliers.
- **Six modes.** The forehand (the player after the dealer) chooses: a trump suit (`D`, `H`, `S`, `C`), `OBE`
  (Obe-abe: high cards win, no trump) or `UNE` (Une-ufe: low cards win, no trump), or **pushes** (`PUSH`, Schiebe):
  then the partner must choose one of the six. The forehand leads the first trick either way.
- **Duplicate.** Every deal is played twice with the teams' cards swapped; your score is your team's points minus
  the opponents' on the same cards, averaged over both games (points per deal). Luck largely cancels.
- **Your bot plays both seats of its team as two separate copies** that never share state.
- **Clock:** 60 s per card, 600 s per trump decision (including the push), measured by the referee. A late, illegal
  or failed answer is replaced by a random legal card and logged. Single legal cards are played for you.

## The protocol (`jass-arena/1`)

Your bot is an HTTP server on port 8080 with three endpoints:

| Request | Answer |
|---|---|
| `GET /healthz` | `200` once you are ready |
| `GET /v1/info` | `{"name": ..., "version": ..., "protocols": ["jass-arena/1"], "rulesets": ["schieber-dup/1"], "deterministic": true, "max_concurrency": 2}` |
| `POST /v1/act` | `{"action": "<one of legal_actions>"}` (optionally `"info": {...}`, at most 4 KB) |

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
you do not know: the protocol may add some. The JSON Schemas are part of `jass-sdk`.

## Run and test locally

```bash
python -m starter_bot                                  # serve on :8080 (Python 3.10+, no dependencies)
python -m starter_bot.match                            # the strategy vs random, practice pairs 0:50, in-process
python -m starter_bot.match --opponent heuristic --pairs 0:300
python -m starter_bot.match --url http://localhost:8080 --opponent heuristic   # your running server, any language
```

`starter_bot.match` plays duplicate pairs on the benchmark's **public practice deals** (`dev-1`, the same deals as
practice runs on the Space) with a local referee (`starter_bot/referee.py`, rules in `starter_bot/cards.py`), and
counts illegal, late and failed answers. Its rules and requests are checked against the official engine and runner
(`tests/test_engine_parity.py`, 300 random games). Opponents: `random` (the board's anchor `random/1`, rating 0)
and `heuristic` (a port of `heuristic/1`, rating about 45).

**Conformance check.** `jass-sdk check http://localhost:8080` runs the benchmark's conformance kit: the info and
health endpoints, legal answers to real positions in all six modes and after a push, unknown fields, determinism
(if you declare it), concurrency and latency. Until `jass-sdk` is on PyPI, ask for access to it; the Space runs the
same kit on every image you register.

```bash
pip install -e '.[dev]' && pytest                      # this repo's tests (rules, strategy, server, probe)
```

## Build and submit

```bash
docker buildx build --platform linux/amd64 -t ghcr.io/<you>/jass-bot:1 --push .
docker buildx imagetools inspect ghcr.io/<you>/jass-bot:1   # the digest: sha256:...
```

Then on the Space, **Submit** (sign in with Hugging Face): register `ghcr.io/<you>/jass-bot@sha256:<digest>` with
the start command `python -m starter_bot --port 8080`, hardware `light` (cpu-basic) or `search` (cpu-xl).

1. We build a **sandbox image** from yours (your image plus a small jail, nothing else) and run the conformance
   check on HF (a few minutes).
2. **Practice**: matches on fresh public practice deals against the references (`random/1`, `zuehlke-rb/1`,
   `pimc-50/1`) and the current version of each of our bot families; your margin with its 95% interval, your
   fallbacks and latency, live on your bot's private page.
3. **Ranking**: 1,000 hidden deal pairs against each reference, exactly as for our own bots; your first ranking run
   waits for an admin's approval. The bot then appears on the board as an outside submission.

## The sandbox: no network

Submitted containers **compute offline**. The jail is the container's first process; before your command runs it
installs a kernel filter (seccomp) that refuses every outgoing connection: no DNS, no internet, no UDP, not even
connections to localhost. Your server can still listen and accept the referee's requests. So:

- bundle everything (weights, tables, books) in the image; nothing can be downloaded at start;
- for several processes use threads, pipes, `socketpair` or shared memory, not local TCP or Unix-socket clients;
- a language-model bot must run its model **inside the image** on the box you chose; calling a hosted model
  cannot work (and provider keys are never given to submissions);
- there are no secrets in your container, and your logs from ranking runs are never shown (the hidden deals stay
  hidden).

`python -m starter_bot --probe-egress` is the bot we prove the sandbox with: it plays like the starter bot and
reports at `GET /v1/egress` whether DNS, TCP, UDP and HTTPS work. Under the sandbox every target reports
`blocked`; the same image without it reports `open`.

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
