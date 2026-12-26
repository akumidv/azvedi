# Measurement — what writing a unit costs, and where the errors come from

**Material:** work of the reference project before azvedi, late November to 2026-12-05. **Made by** its sessions; the counts were moved here,
the raw tables stay there. The rules of a record are in [README.md](README.md); where a model id is not exact, the
source did not hold it.

## Cost by stage

6 sessions of Claude Code (version not recorded), 139 subagent runs. The unit is an equivalent cost: input 1, cache write 1.25,
cache read 0.1, output 5, model prices opus : sonnet : haiku = 5 : 3 : 1. These weights are an assumption. External reviews
are not in it. Subagents made 84 % of the cost, the leading sessions 16 %.

| Stage | Runs | Share of the subagents' cost | Mean time, min |
|---|---|---|---|
| writing a new section | 42 | 47 % | 52.7 |
| rework of a section | 21 | 21 % | 23.8 |
| fixes after a review | 20 | 20 % | 58.0 |
| tools and infrastructure | 26 | 6 % | 9.8 |
| analysis | 17 | 4 % | 6.9 |
| internal audit | 6 | 2 % | 5.6 |
| mechanical work | 7 | 0 % | 1.4 |

Models of the subagents by share of cost: `claude-sonnet-5-5` 83 %, `claude-opus-5-5` 17 %, `claude-haiku-5-5` under 1 %. A stage was
told from the description of a run by rules, so the shares are approximate.

## Pilot: a unit made in stages

Two units, ai 06.05 and backtesting 03.01, 2026-12-05. The harness of Qwen was Qwen Code 0.29.4 when it was probed; the exact ids of the
models are not in the record (`opus`, `sonnet`, `qwen`).

| Stage | Model | Tokens per unit | Time | Result |
|---|---|---|---|---|
| skeleton and list of claims | `opus` | 64k and 87k in all | 95 and 114 s | both accepted, 22 claims each |
| search of sources | `qwen` | 6.4M and 9.1M in, 107k and 132k out | 1279 and 1438 s | both accepted, one with corrections; one claim got no source |
| text and code | `qwen` | 27.1M and 27.5M in, 131k and 200k out | 1815 and 2516 s | one accepted, returned later with 6 defects; the other failed twice, as it was not allowed to run code, and went to `sonnet` |
| check of claims against sources | `sonnet`, clean context | 88k to 243k in all, per round | 109 to 619 s | found defects in nearly every round |
| fixes | `sonnet` | 73k to 316k in all, per round | 124 to 1007 s | see below |
| review | `gpt-6.2-sol` at `xhigh`, and `qwen` | runs 15, 16, 35, 36 of [review.md](review.md) | — | 18 major findings accepted, all by `gpt-6.2-sol` |

## What it says so far

1. Rework and fixes cost nearly as much as writing: 41 % against 47 %.
2. Every round of fixes brought new inaccuracies into the very phrases it rewrote. The check of claims was clean only at the fifth round on ai 06.05
   and at the fourth on backtesting 03.01.
   Asking the fixer for the literal lines of the source behind each phrase made the later defects smaller.
3. A check of claims against sources by a model of the author's family does not replace the review: backtesting 03.01 had a clean last
   round of that check, and the review by the other family then found 11 major errors in it.
4. A cheap model finds sources and can write, but not where it cannot run the code it writes.

## Limits

Two units and one leading session; stages differ in task, so their costs compare only as orders of magnitude. No variant without stages was made on
the same units, so nothing here says that the stages are cheaper.
