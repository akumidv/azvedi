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
