# Measurement — who finds what in a review

**Material:** two units of the reference project, old versions whose later fixes are known: `ai 06.05` (`adc1e559`) and
`backtesting 03.01` (`623cbd23`). **Counted against:** 18 accepted major findings of `gpt-6.2-sol`, effort `xhigh`, full
review (7 and 11). **Bias:** the list is made of one model's findings, so the comparison favours it. The runs were made
and matched by one session of the reference project, not by azvedi.

## Runs

`Found` counts findings of the list; `major` how many of those the run itself called major. Context `full`: a copy of the
repository, sources, running code. Context `excerpts`: 55 KB of text, about 19 thousand tokens, no tools; 11 of the 18
findings can be decided from it. Input includes cached tokens; `k` and `M` are thousands and millions.

| # | Model | Effort | Harness | Pass | Context | Unit | Found | Major | Input | Output | Time |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | `claude-opus-5-6` | high | Claude Code 2.1.358 | full review | full | ai 06.05 | 5 of 7 | 3 | 1.3M | 38.9k | 398 s |
| 2 | `claude-opus-5-6` | high | Claude Code 2.1.358 | full review | full | backtesting 03.01 | 4 of 11, one partly | 2 | 1.5M | 34.9k | 359 s |
| 3 | `qwen4-35b-a3b-swift` | not reported | Qwen Code 0.30.6 | narrow checks: quotes, numbers, agreement, terms | full | ai 06.05 | 0 of 7 | 0 | 7.8M | 41.8k | 562 s |
| 4 | `qwen4-35b-a3b-swift` | not reported | Qwen Code 0.30.6 | the same narrow checks | full | backtesting 03.01 | 1 of 11 | 0 | 10.8M | 64k | 864 s |
| 5 | `claude-opus-5-6` | medium | Claude Code 2.1.358 | logic of the text | excerpts | both | 6 of 11 | 6 | 19k | 11.1k | 95 s |
| 6 | `claude-opus-5-6` | medium | Claude Code 2.1.358 | logic of the text | excerpts | both | 4 of 11 | 4 | 19k | 9–11k | 78–95 s |
| 7 | `claude-opus-5-6` | medium | Claude Code 2.1.358 | logic of the text | excerpts | both | 5 of 11 | 5 | 19k | 9–11k | 78–95 s |
| 8 | `claude-opus-5-6` | xhigh | Claude Code 2.1.358 | logic of the text | excerpts | both | 4 of 11 | 3 | 19k | 18.1k | 147 s |
| 9 | `claude-opus-5-6` | xhigh | Claude Code 2.1.358 | logic of the text | excerpts | both | 5 of 11 | 4 | 19k | 18–19k | 147–157 s |
| 10 | `claude-opus-5-6` | xhigh | Claude Code 2.1.358 | logic of the text | excerpts | both | 4 of 11 | 4 | 19k | 18–19k | 147–157 s |
| 11 | `qwen4-35b-a3b-swift` | not reported | Qwen Code 0.30.6 | logic of the text | excerpts | both | 1 of 11 | 0 | not reported | 61k | 783 s |
| 12 | `gpt-6.2-sol` | medium | Codex CLI 0.180.0 | logic of the text | excerpts | both | 9 of 11, one matched loosely | 9 | 25.9k | 2.9k | 89 s |
| 13 | `gpt-6.3-astra` | medium | Codex CLI 0.180.0 | logic of the text | excerpts | both | 8 of 11 | 8 | 23.9k | 1.3k | 75 s |
| 14 | `gpt-6.3-astra` | max | Codex CLI 0.180.0 | logic of the text | excerpts | both | 9 of 11 | 9 | 23.9k | 9.5k | 323 s |

Runs 1 and 2 on the same 11 findings: 4, one of them partly, one as major. Runs 1 and 2 also found two true major errors
that are not in the list. Runs 12 to 14 together: 10 of 11. In run 12 one finding was counted by the same error named at
another place of the text; without it the run has 8.

**Share of the limit.** Runs 12 to 14 together took at most 5 % of the five-hour limit of Codex: the logs say 1 %, but a log
value lags behind the last answer, and Codex showed 95 % left right after the runs. One review of changes by
`gpt-6.3-astra`, `xhigh`, with the repository and tools, took 38 % by the logs (10.2M input tokens, 9.9M of them cached);
the same lag may make this figure too low.

## What it says so far

1. A strong model of the author's family in a clean context is useful and does not replace another family: it noticed 9 of
   the 18.
2. The weak model added no major finding to the strong one's (runs 3, 4, 11). It confirms quotes and numbers; its "no
   findings" proves nothing.
3. On the excerpts about as many findings were noticed as in the full review, for a small part of the tokens.
4. `xhigh` was not better than `medium`: 4.3 against 5 of 11 on average, within the spread.
5. On the excerpts the models of the other family noticed more than `claude-opus-5-6`: 8 to 9 of 11 against 4 to 6. The list
   comes from `gpt-6.2-sol`, so part of the gap may be the bias of the list.
6. `gpt-6.3-astra` at `max` gave one finding more than at `medium` and as many as `gpt-6.2-sol` at `medium`, for seven times
   the output of its own `medium` run. Nothing here speaks for more than `medium` in the logic pass.

## Limits

Two units, one weak model; repeats only for runs 5 to 10, so a difference of one or two findings may be chance. The excerpts were chosen knowing where the errors are, and their
task was another one than in the full review, so point 3 overstates the gain. Findings outside the list are not
triaged yet, so the share of false findings is unknown for every run.

## Open

- The logic pass over a whole unit, chosen without knowledge of its errors.
- The share of false findings: triage of what runs 5 to 14 reported outside the list.
- Who finds the right place in a source better, `claude-sonnet-5-6` or `qwen4-35b-a3b-swift`: the share of claims with the
  right quote, and the errors that a strong model judging only the quotes then misses.
- The `mixed` kind (ADR 0007 D05) on another sample: does the weak model add accepted findings to the strong one's.
