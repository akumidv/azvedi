# ADR 0006 — Token economy: a verifier orchestrates, workers execute

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §16. Blocks are accepted commitments; open questions stay in the design.

Generating and reading text with a strong model is the method's dominant running cost: once sources are included, a
review pack is many times the size of the article it reviews. The owner directed that economy be part of the method
from v1: every step runs at the cheapest level whose output can be checked, and the strong model spends tokens only on
judgement. These blocks record that directive; they carry no decision code of their own.

D-CARDS (how much of a source the reviewer must read, §16 rule 3) is accepted in [0002 D03](0002-evidence.md#d03).

<a id="d01"></a>
### D01 — Levels of work, mapped to engines by the contract

Decision-ID: DEC-0006/D01 · Code: (owner directive)

- **Scope:** who does each step of authoring and review, and how engines are chosen.
- **Premises:** the method names no models (AGENTS.md hard rules); much of the cost is input that a cheap reader could
  condense (Grounds, "Levels of work").
- **Choice:** four levels — `tool` (azvedi code, no tokens, everything decidable), `worker` (an economical model,
  mechanical reading and search), `author` (a mid-level model, writes once from a brief and accepted cards),
  `verifier` (a strong model: decomposes, routes, accepts or rejects worker output, chooses the rung or narrows,
  triages, writes the theme outline and the unit skeleton as separate tasks). The independent reviewer of §7 is a
  verifier-level pass by a different model family. Amended by
  [DEC-0007/D02](0007-scope-and-review-independence.md#d02): when no other family is available, the same family in a
  clean context. The consumer's
  contract maps each level to an engine; no model name enters the method.
- **Alternatives rejected:** one strong model end to end — pays strong-model rates for input a cheap reader could
  condense (Grounds).
- **Consequences:** `study.toml` declares engines per level (§5); spend is recorded by level and kind (§13).
- **Reconsider if:** the M0 pilot shows the level split costs more in rework than it saves.
- **Links:** design §5, §7, §13, §16; spec R22–R25 (token economy).

<a id="d02"></a>
### D02 — Tools before tokens; workers return tool-verifiable facts

Decision-ID: DEC-0006/D02 · Code: (owner directive)

- **Scope:** what a model may be asked to do, and what a worker may return.
- **Premises:** a cheap model judging support is trust that cannot be checked (Grounds); a quote, a key, a brief or a
  hunk can be verified mechanically (§16 rule 2).
- **Choice:** a model never does what a tool can decide; `check` is green before any review pass. Workers return only
  quote cards, TOC cards, candidate keys, authoring briefs or editorial hunks, and the tool checks each by kind:
  quote-card and toc-card — exactly one occurrence in the bounded window ([0002 D03](0002-evidence.md#d03));
  source-search — key grammar and address status; brief — referential integrity of the cited ids and spans; hunk —
  applies to its declared span only. The coverage corpus brief for outline and skeleton packs is assembled by the tool
  from unit ids, declared outcomes and digests, with no model. Authoring briefs stay worker-made but extractive: each
  item cites a unit id or claim id and a tool-verified span, and they are advisory. A model writes a hunk; the tool
  applies an approved hunk exactly. Hunks are computed over the canonical content of §6, block by block; the
  canonicaliser maps each canonical block to the raw line range it came from, the tool replaces that raw range, and
  the application succeeds only when the resulting digest equals the hunk's declared target digest. Hunk kinds are
  `apply-hunk-editorial` (a worker writes it) and `apply-hunk-substantive` (the author writes it). Support,
  sufficiency, correctness and the rung are judged only at verifier level. Under delegation, author-commissioned
  cards reach the reviewer as tool-verified text without the worker's opinion; the pack lists every cited key and
  outcome-required claim without a card; the reviewer may commission its own cards.
- **Alternatives rejected:** a cheap model judging support — the claim could pass on a check nobody can repeat.
- **Consequences:** `sources/` gains quote cards and their verifier (`azvedi cards verify`); a card is evidence
  material, never acceptance; a missing card becomes a finding, not a silent gap; no model output reaches a unit file
  except through a tool-applied hunk.
- **Reconsider if:** tool-verified cards are found to mislead reviewers systematically (verbatim yet out of context).
- **Links:** design §7, §8, §16 rules 1–2; spec R22–R25 (token economy).

<a id="d03"></a>
### D03 — Escalate on signal, one level at a time; budgets stop

Decision-ID: DEC-0006/D03 · Code: (owner directive)

- **Scope:** when work moves to a costlier level, and what happens when spending exceeds a declared budget.
- **Premises:** most steps succeed at the cheapest adequate level; no measured budget numbers exist yet (§16 rule 8).
- **Choice:** work starts at the cheapest adequate level and moves up one level only on a signal: a tool verification
  failed twice, a worker flags uncertainty or returns nothing, the verifier rejects a card or asks for a span; a tool
  span read is not an escalation. Retries are counted per work item; escalation stops at `verifier`, and a second
  verifier failure stops the run with a report. On the source ladder, searching for R1 mirrors, R2 copies and R4 lines
  is worker work, proving identity is tool work, accepting a rung or narrowing to R5 is verifier work. A contract may
  declare token budgets per call kind, per unit and per run. Before every call the driver reserves the estimated input
  plus a capped output allowance against every declared cap, delegated and parallel calls included, and refuses the
  call if the reservation does not fit; after the call it reconciles with the provider's usage, and when the engine
  reports none the reservation is recorded as spend. A refused call stops the run with a report, and the owner raises
  the budget or narrows the task.
- **Alternatives rejected:** escalation by default or overrun with a warning — neither is named in the design as an
  option; both would hide spend that §13 must measure.
- **Consequences:** escalations are recorded by trigger (§13); the package ships no default budget numbers until the
  M0 pilot has measured them; parallel calls cannot jointly exceed a cap, because each reserves before it starts.
- **Reconsider if:** M0 shows a signal that fires too late to save the cost it guards.
- **Links:** design §8, §13, §16 rules 4 and 8; spec R22–R25 (token economy).

<a id="d04"></a>
### D04 — Pay once, reuse by content id; cache-stable packs; short outputs

Decision-ID: DEC-0006/D04 · Code: (owner directive)

- **Scope:** reuse of paid work, pack layout, and the size of outputs at the top level.
- **Premises:** the digest and source ids already identify content exactly (§6, §8); engines with prompt caching reuse
  a stable prefix.
- **Choice:** cards are cached by `key@version#sha256` plus the claim digest, briefs by the unit digest, reports while
  the digest holds, source copies by sha256; an unchanged digest is not re-reviewed in the same mode at the same or
  lower independence without a new signal; a change review receives the tool-computed hunks, the impact set and the
  previous findings and dispositions; `evidence-changed` and `evidence-stale` reopen only the affected cards. Every
  pack puts its stable parts first in a fixed order (method, checklist, contract rules, theme rules) and is assembled
  deterministically. The verifier returns findings (capped) and patch hunks, never a rewritten article.
- **Alternatives rejected:** re-reviewing whole units on every change — the §6 stamp gate already accepts the previous
  acceptance plus the reviewed diff.
- **Consequences:** `azvedi pack <kind> <unit>` emits deterministic packs; pack and review modes (`full`, `change`,
  `evidence`, `upgrade`, `editorial`, `pre-check`) and the impact set follow [0001 D06](0001-trust-loop.md#d06); the
  previous report's findings and dispositions are extracted verbatim by the tool, never summarised by a model; the
  tool applies approved hunks (D02).
- **Reconsider if:** scoped change reviews miss defects that whole-unit reviews would have caught.
- **Links:** design §6, §7, §14, §16 rules 5–7; spec R22–R25 (token economy).

<a id="d05"></a>
### D05 — A hook holds the main session to its role

Decision-ID: DEC-0006/D05 · Code: D-DELEGATE-HOOK

- **Scope:** how the levels of D01 are kept in a session that talks to the learner.
- **Premises:** a text alone does not hold: in a recorded month of the reference's main session about fifty reads and fifty edits stood
  against six delegations, and the rule was forgotten after the context was compacted. The harness reports each tool call before it
  runs and marks the calls of subagents.
- **Choice:** `init` and `sync` register one hook, `azvedi hook delegation`, chosen by `[delegation].mode` of the contract: `off`,
  `remind` or `enforce`. At the start of a session it repeats who does what. It denies the main session an edit of a unit's article, code or
  charts beyond a few lines, by the edit tools or by the shell. Long reading gets a reminder and then a request to confirm, never a
  denial: whether a read is judgement or gathering is not decidable by a program. Subagents are exempt. The project names its agents
  or models in `[delegation]`; the method and the messages name levels.
- **Alternatives rejected:** a score of all calls with a reminder only — it resets on the first delegation and would hardly have fired
  in the recorded sessions; denying long reading — it would block the acceptance of work.
- **Consequences:** a wrong denial costs one more step, because the message names the way on; the learner relaxes the hook in the
  contract, not in the chat; a failure of the hook lets the call through. The first harness is Claude Code; another one needs its own
  adapter of input and output, the decisions are shared.
- **Reconsider if:** denials are mostly worked around through the shell, or the levels change.
- **Links:** `method/delegate.md`; design §16; spec R40.

<a id="d06"></a>
### D06 — The user registers who does each kind of work; what fails is replaced from the user's list

Decision-ID: DEC-0006/D06 · Code: D-WORK-ROUTES, D-WORK-TABLE, D-REVIEW-FALLBACK

- **Scope:** who runs a kind of work, a review or work of the `worker` level, when several harnesses and models are at hand.
- **Premises:** users have different harnesses and models, and the main session itself may run in any of them; one line in
  `[delegation]`, "mechanic (haiku)", means nothing to a session in another harness. A cheap external executor fails for reasons that
  pass: a limit, a sign-in, the network. Asking it again at every task wastes time.
- **Choice:** D-WORK-TABLE (a): one table `[work]` names, for each kind of work, the executors in the order to try them, each
  `harness:model@effort`, for example `review = ["codex:<model>@high"]`, `source-search = ["qwen:<model>", "own"]`. `own` is the model of
  the harness the session runs in; `[own]` names it per harness. `study.toml` holds the project's default; a file in azvedi's folder of the user's
  configuration overrides it kind by kind on that machine. The programs (adapters) are declared per harness. `[work]` takes over the choice of
  model, effort and order from `[engines]`. No name of a harness or a model is built into azvedi.
  D-REVIEW-FALLBACK (a): a review whose engine cannot be reached goes on with the next one of the user's list, only when that one is of
  the `verifier` level and of another family than the author; never `own`. The replacement is printed and recorded in the run. An engine
  named with `--engine` is not replaced, and neither is one that answered badly: only an access failure counts.
  `azvedi work KIND TASK` runs the first executor that is not known to be down and checks the result by tool. When all are down or none is registered
  it says so and names the way back: the worker-level model of the harness the session runs in, or only the level when none is
  registered. The main session then runs that itself.
  An access failure (no program, no sign-in, a limit, the network, no answer in time) is remembered for 30 minutes, a setting, or until the
  reset time the executor reports; then it is tried again. A bad result is not remembered: one more try, then a level up. An error in the
  task stops the command.
  The project decides whether its texts may go to an external executor at all (off by default) and which folders never do.
  First kinds: `source-search` and `quote-card`, because a tool can check them against a copy.
- **Alternatives rejected:** the main session starts the executor and the command only names it — a failure is then remembered only if the
  session reports it; executors only on the machine — the project's
  review engine and its other work would be set in two places (the file on the machine still wins, so a shared contract binds no one);
  a review that always stops when its engine is down — the work waits for a limit to pass.
- **Consequences:** each harness needs an adapter, as the review engines do; the spend record says who did the work and whether it was the way back.
  The memory of failures lies in `.azvedi/`, out of git. Reviews by different engines find different things, so the record of a
  replacement is needed to compare them. Built first: the kind `review` (R46); the kinds that followed are in [D07](#d07).
- **Reconsider if:** the way back is taken most of the time, or checked results of external executors are refused more often than those of the own model.
- **Links:** [D01](#d01), [D03](#d03), [D05](#d05); design §16.

<a id="d07"></a>
### D07 — The first kinds of `azvedi work` only read; writing stays in the session's own harness

Decision-ID: DEC-0006/D07 · Code: D-WORK-KINDS

- **Scope:** which kinds of work `azvedi work` runs. Changes the first kinds named in [D06](#d06).
- **Premises:** the method gained the check for gaps and the check of general phrases, both reading only, and both on the limit of the main harness. In the trial the
  planner and the checker were one model, so what both miss was seen by nobody.
- **Choice:** (a) `plan`, `gap-check`, `phrase-check` and `source-search`, besides `review`. `write` and `edit` are listed too, and for them the command only names the agent. `own` stands for the
  agent of the session's harness by level, `[own.<harness>]` with `strong`, `author`, `worker`; the command names it and starts nothing. An engine gets a folder with the files named for the
  task and nothing else. The project lists in `external` the kinds that may leave it, none by default, and in `never` the files that never do; the machine's file cannot widen either.
- **Alternatives rejected:** (b) only `source-search` and `quote-card`, as D06 had it — their answers can be checked by a command, but the new checks stay on the main limit; (c) writing by an
  outside engine as well — it needs write access to the project, and an error in an article costs more than is saved.
- **Consequences:** a command checks only the quotations of `source-search`, word for word against the copy; the main session judges every other answer. The first version searches the copies
  given to it, not the network. An answer in the wrong form is asked for once more and then stops the command; going a level up stays with the main session.
- **Reconsider if:** most rows of an outside engine are refused, or `own` does nearly all the work.
- **Links:** [D06](#d06); spec [R54](../specs/azvedi.spec.md).
