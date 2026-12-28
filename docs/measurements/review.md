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

## Whole and change reviews of working units

Reviews the reference project made for its own work, with its own tool `content_review.py` unless said otherwise: a working
folder with the repository, network and shell. Not counted against a list: `Reported` is major + minor, `Rejected` is what
the triage refused. `Limit` is the share of the five-hour limit of Codex between the start of this session and the start of
the next one; the last session of a row of runs has only a lower bound. Harness: Codex CLI 0.180.0 for runs 19 to 28, not
recorded for 15 to 18, 29 and 30; Qwen Code 0.30.6 for 31 to 34, not recorded for 35 and 36. Dates are in 2026.

| # | Date | Model | Effort | Kind | Unit | Reported | Rejected | Input | Output | Time | Limit |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 15 | 12-05 | `gpt-6.2-sol` | xhigh | whole | ai 06.05 | 7 + 7 | 0 of the 7 major | 2.7M | 18.8k | not recorded | not recorded |
| 16 | 12-05 | `gpt-6.2-sol` | xhigh | whole | backtesting 03.01 | 11 + 5 | 0 of the 11 major | 5.4M | 20.8k | not recorded | not recorded |
| 17 | 12-05 | `gpt-6.2-sol` | xhigh | whole section, 4 units | backtesting 01 | 10 + 10 | not triaged | 6.2M | 21.5k | 533 s | not recorded |
| 18 | 12-05 | `gpt-6.2-sol` | medium | the same as 17 | backtesting 01 | 6 + 14 | not triaged | 5.9M | 14.5k | 384 s | not recorded |
| 19 | 12-26 | `gpt-6.2-sol` | medium | whole | ai 06.06 | 2 + 9 | 1 minor | 2.3M | 12.2k | 446 s | ≥ 6 % |
| 20 | 12-26 | `gpt-6.2-sol` | high | whole | backtesting 04.01 | 2 + 12 | 0 | 5.8M | 16.3k | 460 s | 13 % |
| 21 | 12-26 | `gpt-6.2-sol` | high | whole | backtesting 04.02 | 3 + 11 | 0 | 5.8M | 14.3k | 444 s | 12 % |
| 22 | 12-26 | `gpt-6.2-sol` | high | whole | ds 03.05 | 6 + 11 | 1 major, 1 minor | 1.8M | 10.7k | 283 s | 6 % |
| 23 | 12-26 | `gpt-6.2-sol` | medium | change, after 29 | ai 06.05 | 1 + 7 | 0 | 5.5M | 14.5k | 647 s | 10 % |
| 24 | 12-26 | `gpt-6.2-sol` | medium | change, after 30 | backtesting 03.01 | 1 + 7 | 0 | 4.4M | 12.5k | 527 s | 9 % |
| 25 | 12-26 | `gpt-6.2-sol` | medium | change, after 19 | ai 06.06 | 0 + 7 | 0 | 1.8M | 9.4k | 249 s | 5 % |
| 26 | 12-26 | `gpt-6.2-sol` | medium | change, after 20 | backtesting 04.01 | 2 + 7 | 0 | 5.4M | 13.1k | 418 s | 12 % |
| 27 | 12-26 | `gpt-6.2-sol` | medium | change, after 21 | backtesting 04.02 | 2 + 6 | 0 | 14.4M | 29.2k | 1000 s | 23 % |
| 28 | 12-26 | `gpt-6.2-sol` | medium | change, after 22 | ds 03.05 | 3 + 7 | 0 | 1.9M | 10.4k | 278 s | ≥ 6 % |
| 29 | 12-26 | `gpt-6.3-astra` | xhigh | change since 15 | ai 06.05 | 4 + 14 | 0 | 10.1M | 23.9k | not recorded | ≤ 39 %, overlaps other runs |
| 30 | 12-26 | `gpt-6.3-astra` | xhigh | change since 16 | backtesting 03.01 | 6 + 10 | 0 | 10.2M | 20.0k | not recorded | 38 % |
| 31 | 12-26 | `qwen4-35b-a3b-swift` | not reported | change since 15 | ai 06.05 | 0 + 2 | see note | not recorded | not recorded | not recorded | — |
| 32 | 12-26 | `qwen4-35b-a3b-swift` | not reported | change since 15 | ai 06.05 | 0 + 1 | 0 | not recorded | not recorded | not recorded | — |
| 33 | 12-26 | `qwen4-35b-a3b-swift` | not reported | change, after 29 | ai 06.05 | 0 + 2 | not triaged | not recorded | not recorded | not recorded | — |
| 34 | 12-26 | `qwen4-35b-a3b-swift` | not reported | change since 16 | backtesting 03.01 | 0 + 1 | see note | not recorded | not recorded | not recorded | — |
| 35 | 12-05 | `qwen`, exact id not recorded | not reported | whole | ai 06.05 | 1 + 7 | the 1 major | 5.6M | 84.2k | not recorded | — |
| 36 | 12-05 | `qwen`, exact id not recorded | not reported | whole | backtesting 03.01 | 0 + 9 | 0 | not recorded | not recorded | not recorded | — |
| 37 | 12-25 | `gpt-6.2-sol` | medium | whole, by `azvedi review`, Codex CLI 0.179.0 | backtesting 04.01 | 10 + 0, two blocking | 0 | 0.26M | 3.0k | 78 s | not recorded |
| 38 | 12-27 | `gpt-6.2-sol` | high | whole, by `azvedi review` | ds 03.05 | 7 + 3, five blocking | 0 | 0.63M | 8.9k | 239 s | not recorded |
| 39 | 12-27 | `gpt-6.2-sol` | medium | change, after 38, by `azvedi review` | ds 03.05 | 1 + 1, one blocking | 0 | 0.72M | 7.2k | 223 s | not recorded |
| 40 | 12-27 | `gpt-6.2-sol` | medium | change, after 39, by `azvedi review` | ds 03.05 | 3 + 3 | 0 | 0.42M | 4.1k | 131 s | not recorded |
| 41 | 12-27 | `gpt-6.2-sol` | high | whole, after 40, by `azvedi review` | ds 03.05 | 6 + 2, one blocking | 0 | 1.04M | 11.1k | 283 s | not recorded |
| 42 | 12-27 | `gpt-6.2-sol` | medium | change, after 41, by `azvedi review` | ds 03.05 | 3 + 0, one earlier finding still open | 0 | 0.51M | 5.4k | 174 s | not recorded |
| 43 | 12-27 | `gpt-6.2-sol` | medium | change, after 42, by `azvedi review` | ds 03.05 | 2 + 0 | 0 | 0.26M | 2.3k | 91 s | not recorded |
| 44 | 12-27 | `gpt-6.2-sol` | high | whole, the original text of run 38 under the new rules, by `azvedi review` | ds 03.05 | 13 + 10 | not triaged | 0.94M | 14.6k | 341 s | not recorded |

Notes. The triage of runs 31 and 34 holds one refused row each, counted there together with remarks outside the findings.
The model of 31 to 34 is the one the session of runs 3, 4 and 11 used on the same day; their reports name only the harness.
Runs 15 and 16 made the reference list of runs 1 to 14. Between runs 37 and 20 the text was fixed, so they do not compare.

**One article that does not converge.** ds 03.05 went through runs 22 and 28, was fixed after each, and then through 38 to 43: eight
reviews by one model, 31 major findings, and the last one still found two. By the count of the session that ran the trial,
four of the six findings of run 40, five of the eight of run 41 and all five of runs 42 and 43 speak of text that had stood in the article
since the start. Run 38 returned exactly ten findings, the limit the method set. The late ones are edge cases (a tie at one point, a forest of
equal trees, a penalty of zero) and general phrases of a definition or a summary that lack their condition ("the kernel makes the
boundary non-linear"). Once the fixes were held to narrowing, runs 42 and 43 had no blocking finding. Uncached input of runs 38 to 43: 84k, 65k, 44k,
87k, 60k and 38k; the separate step that solves the self-check took 14k to 17k of it each time. A change review of 14 places reached 14
claims, so it was only a quarter cheaper than the whole one; one of 3 places cost less than half.

**The new rules on the original text** (run 44: narrower severities, no limit on major findings, every general phrase checked). Of the 20 blocking and major findings that all
earlier runs together made and that apply to that text, one run named 12: 9 as serious, 3 as minor by the new meaning; 2 in part, 6 not at all. Three of the six are
edge cases; three are real misses: a diagram against the computed boundary, a number beside the wrong case, the comment after a self-check answer.
The first run under the old rules had 7 + 3 on the same text. Of the serious findings nobody had made before, four concern the article: all right in
substance, one of them with a wrong counterexample, the severity undisputed for one only. The code rerun failed in the separate copy and the review went on, so six
claims resting on code were not judged. One run; the spread between runs is not measured. The matching was made by `claude-haiku-5-5`, disputed pairs by the session that led the check.

**`medium` against `xhigh`, one text each time, same prompt** (`gpt-6.2-sol`, 2026-12-05):

| Object | xhigh, major + minor | medium, major + minor | Uncached input | Output |
|---|---|---|---|---|
| a design document of a process | 11 + 4 | 10 + 2 | 274k against 153k | 14.6k against 9.5k |
| section backtesting 01, runs 17 and 18 | 10 + 10 | 6 + 14 | 271k against 223k | 21.5k against 14.5k |

On the document both found nearly the same. On the section with calculations `medium` missed four major errors of logic and
mathematics that `xhigh` had, and found two that `xhigh` had missed or called minor.

**What the change reviews found.** The six repeated reviews by `gpt-6.2-sol` (23 to 28) reported 9 major findings. By the
reviewer's own labels 8 of them were brought in or made worse by the fixes, one was older and stood in a paragraph that
the fix touched. Two of the 9 stood in the summary of the theme, not in the unit's folder.

**Earlier reviews, 2026-11-28 to 12-04.** 17 sections, 321 findings, 156 of them major (Codex; model, effort and version not
recorded; without network). Accepted 302, refused 15, unknown 4; all refusals were about procedure. Kinds: mathematics
and logic 34 %, edge cases of code and engine logic 17 %, text or chart against code 16 %, agreement between files 8 %, format 8 %, depth for a beginner
6 %, sources 5 %, market conventions 5 %. A lost condition or a too general statement is the most frequent error, 65 of 321.

## The check of general phrases, one text by two models

**Material:** the first text of backtesting 05.02, before any check, 2026-12-28. **Counted against:** the 10 major general phrases the later reviews by `gpt-6.2-sol` found
(8 in the full review, 2 in the first change review). **Bias:** these 10 are what stayed after the check by haiku, so its zero follows from the choice of the list; only the count of the other model
says something. The instructions differed too: the second asks to write down the case that was tried. One run each, matched by the session of azvedi. Harness: Claude Code,
version and effort not recorded.

| Model | Rows | With a counterexample | Of the 10 | New input | From the cache | Output | Time |
|---|---|---|---|---|---|---|---|
| `claude-haiku-5-5` | 59 | 18, and 3 not verified; 19 rows accepted | 0, by the choice of the list | 114k | 1.14M | 38k | 438 s |
| `claude-opus-5-6` | 82 | 42, not triaged | 4, and 2 partly | 123k | 0.67M | 36k | 347 s |

`claude-opus-5-6` missed four: a definition without the risk-free rate, equal weights of a mixture, a threshold taken from a non-positive maximum, a definition of PBO. It named places no review
had: averaging over fewer cells pulls the choice to the edge of the grid, and a commission margin counted on the history the configuration was chosen on. Both were counted again on other
random paths: the edge is chosen in 64 % of histories by the maximum and in 87 % and 93 % by the averages of radius 1 and 2; the margin is 0.135 (error 0.008) against the 0.259 of the
text. The article had its stamp by then.

On the next article, backtesting 05.01, the check by `claude-opus-5-6` (62 rows with a remark, 59 accepted) was followed by a full review with 6 major findings, one of them a general phrase and
one a borderline case.

## What it says so far

1. A strong model of the author's family in a clean context is useful and does not replace another family: it noticed 9 of
   the 18.
2. The weak model added no major finding to the strong one's (runs 3, 4, 11), and its reviews 31 to 36 reported one major
   finding, a false one. It confirms quotes and numbers; its "no findings" proves nothing.
3. On the excerpts about as many findings were noticed as in the full review, for a small part of the tokens.
4. **Effort.** On short excerpts `xhigh` and `max` gave no more than `medium` (runs 5 to 10, 12 to 14). On a whole section with
   calculations `medium` missed four major errors that `xhigh` had (runs 17, 18). So `medium` is supported for changes, short
   passes and documents, not for the first review of a whole unit. `high` was never compared with another effort on one text.
5. On the excerpts the models of the other family noticed more than `claude-opus-5-6`: 8 to 9 of 11 against 4 to 6. The list
   comes from `gpt-6.2-sol`, so part of the gap may be the bias of the list.
6. **False findings are rare at a strong model.** Runs 19 to 30 of the two Codex models: 140 findings, 3 refused, each because of a
   project rule and none as wrong. The triage was made by the session that led the writing, so this is a record of
   decisions, not an independent measure of precision.
7. **Fixes bring new errors.** Five of six repeated reviews found a new major one, nearly always in the changed text. That speaks
   for a review of changes after every fix, and for its scope: the changed places and what depends on them.
8. **Reading the repository is what costs.** A review with the reference's tool read 1.8M to 14.4M tokens, 5 to 23 % of the
   five-hour limit; `azvedi review` over a prepared copy read 0.26M to 1.04M (runs 37 to 43). On ds 03.05, at the same model and
   effort, a whole review read 1.8M with the old tool (run 22) and 0.63M and 1.04M with azvedi. The texts differ by fixes, so
   this compares cost, not quality.
9. **"Review until nothing major is found" does not end** when an edge case counts as major: every pass picks other ones from the
   same text (runs 38 to 43). A stop needs a narrower meaning of major, not more rounds. With it one
   run found directly 12 of the 20 serious findings that had taken six runs (run 44).

## Limits

Two units, one weak model; repeats only for runs 5 to 10, so a difference of one or two findings may be chance. The excerpts were chosen knowing where the errors are, and their
task was another one than in the full review, so point 3 overstates the gain. Findings of runs 1 to 14 outside the list are not
triaged yet. Runs 15 to 43 were made for work, not for comparison: texts, prompts and efforts differ between them.

## Open

- The logic pass over a whole unit, chosen without knowledge of its errors.
- The triage of what runs 5 to 14 reported outside the list.
- `high` against `medium` on one whole unit: `high` is in use for first reviews and rests on no comparison.
- Errors in files that repeat the unit's statements (a theme's summary): the review copy of azvedi does not hold them.
- Who finds the right place in a source better, `claude-sonnet-5-6` or `qwen4-35b-a3b-swift`: the share of claims with the
  right quote, and the errors that a strong model judging only the quotes then misses.
- The `mixed` kind (ADR 0007 D05) on another sample: does the weak model add accepted findings to the strong one's.
