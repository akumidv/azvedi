# ADR 0003 — Graph, similarity and plans

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §9–§11. Blocks are accepted commitments; open questions stay in the design.

Plans are produced by code only, as pure functions of the graph, statuses, learner state, the contract and an explicit
planning date (§11). Five choices bound the graph those plans read — where it lives and how rich it is in v1 — the
place of similarity, where a model may propose but never decide, what a plan does with prerequisites a model proposed
and nobody acknowledged, and what a plan is computed for and how it explains itself.

<a id="d01"></a>
### D01 — The graph lives in memory only

Decision-ID: DEC-0003/D01 · Code: D-GRAPH-STATE

- **Scope:** whether the prerequisite graph is a committed artifact or a projection.
- **Premises:** the graph is fully derivable from declarations and builds in milliseconds (§9); a committed artifact
  written by `check` would rewrite tracked files in pre-commit and add a staleness axis (Grounds).
- **Choice:** `plan`, `check` and `reader` build the graph in memory from declarations; nothing is committed. The
  `graph` verb dumps or inspects it on demand.
- **Alternatives rejected:** (b) a committed artifact written by `check` — pre-commit rewrites and a second source of
  truth that can go stale.
- **Consequences:** no tracked file changes when `check` or `plan` runs; every consumer of the graph shares one
  builder in `graph/` (stdlib core).
- **Reconsider if:** building the graph stops being cheap enough to repeat on every command for a real consumer corpus.
- **Links:** design §3, §9; spec [R14](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — A minimal v1 graph: `unit`, `requires`, `gap`

Decision-ID: DEC-0003/D02 · Code: D-GRAPH-V1

- **Scope:** node and edge kinds of the v1 graph.
- **Premises:** 88 reference units declare prerequisites (under two disjoint labels) and none carries a claim, term or
  value declaration (§2); the superseded study-graph, declaration-forms and graph-pipeline designs describe a process
  no pilot has tested.
- **Choice:** nodes `unit` and `gap` (a declared prerequisite that resolves to no unit, distinct from *unknown*); edge
  `requires` (hard or soft, optionally conditional on goal, role or branch). Each edge carries `asserted_by`
  (`human`|`model-proposed`) and `extracted_by` (`parser`|`model-with-quote`). Claims, terms, values, vocabulary,
  domains and stamp-by-node-set are post-pilot research and gate no stamp in v1.
- **Alternatives rejected:** (b) the superseded full ontology now — freezes a process the pilot has not tested
  (Grounds); a single `origin` field instead of two — rejects parser-read human edges and lets agent-written drafts
  order plans (Grounds).
- **Consequences:** three declaration states stay distinct — an explicit empty declaration (the prerequisites marker
  with the contract's `label.none`: the unit needs nothing), no declaration (*unknown*, reported as uncertainty) and a
  declared prerequisite that resolves to no unit (`gap`); `azvedi graph` prints a byte-stable dump (nodes and edges
  sorted by id, one canonical line each, fields in a fixed order), so a relation change reads as a clean diff; a hard
  cycle fails only the plans that touch it; an unacknowledged model edge no longer orders anything (D04); a human edge
  from an unstamped unit is flagged `unreviewed-ordering`; the post-pilot deltas return as separate spec deltas in the
  order of design §9, each closing its named defect.
- **Reconsider if:** the graph pilot shows a post-pilot kind earns its maintenance.
- **Links:** design §9; spec [R14, R15](../specs/azvedi.spec.md); backlog A6, A8, A9.

<a id="d03"></a>
### D03 — Similarity behind a port; learned deciders external

Decision-ID: DEC-0003/D03 · Code: D-DECISION

- **Scope:** model-assisted proposals (`placement`, `duplicate`, `prerequisite`, `change-class`; `synonym` post-pilot)
  and where their engines live.
- **Premises:** these are closed choices a model can propose and a human or reviewer accepts (§10); the core is
  stdlib-only (ADR [0005 D01](0005-packaging-attachment.md#d01)); akmon's `metis` design already defines `ask`/`answer`/
  `outcome` messages and statistical promotion of deciders.
- **Choice:** a similarity port in the core with a stdlib lexical default (BM25 over unit text); embedding similarity
  and learned deciders come from an external decision module through a process adapter (JSON on stdin/stdout) or a
  library adapter configured in the contract. azvedi depends on the message schema, never on akmon. Proposals never
  stamp, change a status, order a plan or count as evidence; accepted outcomes are fed back.
- **Alternatives rejected:** (b) no similarity in v1 — leaves capture, duplicate and prerequisite proposals without a
  home; (c) embeddings in an azvedi extra — an extra would keep the core stdlib, but azvedi would
  then own an embedding model, its index and the statistics of decider promotion, which the external module (akmon's
  `metis` design) already owns and can serve other projects; azvedi keeps only the message schema; model-decided order or status — breaks plans-by-code and the tool-only stamp (Grounds).
- **Consequences:** `similarity/` is a named core package; the `capture` skill uses `placement`; a `prerequisite`
  proposal stays out of plan ordering until acknowledged and is listed in the plan's `proposals` section (D04). An
  embedding score is model-versioned and not tool-verifiable, so it is never a `tool`-level fact: through the adapter it
  only ranks candidates for retrieval points (source-search prefiltering, coverage mapping candidates, `placement`,
  `duplicate`, `prerequisite`, clustering of near-duplicate cards), and never decides support or sufficiency, a rung, a
  review verdict, scope acceptance, contamination or independence, plan order or dates, or any status. An adapter that
  offers it records the model and its revision, keeps a content-addressed index invalidated by unit and source digests,
  works from an offline snapshot, never touches a digest or a stamp, and reports a quality check per material
  language. azvedi records the model and revision named in every answer and refuses an answer that names none. It
  is not in M0: the pilot first measures BM25 recall and pack spend, and the adapter is added only where source-search
  or coverage recall is the measured bottleneck.
- **Reconsider if:** the lexical default proves useless for `placement` and `duplicate` in the pilot and no external
  module is available to consumers.
- **Links:** design §10, §11; spec [R18](../specs/azvedi.spec.md).

<a id="d04"></a>
### D04 — Plans read only human-asserted or acknowledged edges

Decision-ID: DEC-0003/D04 · Code: D-PROPOSALS

- **Scope:** what a plan does with `model-proposed` `requires` edges that no human has acknowledged — from outline
  prerequisites ([0007 D03](0007-scope-and-review-independence.md#d03)) or `prerequisite` proposals (D03).
- **Premises:** plans are produced by code only, and a model never chooses the order (AGENTS.md hard rules); a
  proposed prerequisite may still be one the learner needs.
- **Choice:** option C — a plan is computed only from human-asserted or acknowledged edges. Unacknowledged
  `model-proposed` edges never enter closure, ordering or cycle detection; the plan report lists them in a `proposals`
  section with the order change each would cause.
- **Alternatives rejected:** (b) include unacknowledged edges and flag them — a model proposal would change the order,
  which plans-by-code forbids; (c) drop them silently — the learner loses a likely prerequisite with no sign.
- **Consequences:** acknowledging an edge (`coverage --ack-edges`, or a human declaration) is the only way it orders a
  plan; a human-declared edge from an unstamped unit is still flagged `unreviewed-ordering` (D02).
- **Reconsider if:** learners ignore the `proposals` section and miss real prerequisites.
- **Links:** design §9, §11, §17; spec [R18.3](../specs/azvedi.spec.md).

<a id="d05"></a>
### D05 — Plans are computed per declared track and explain themselves

Decision-ID: DEC-0003/D05 · Code: D-TRACKS

- **Scope:** what a plan is computed for and how it explains itself.
- **Premises:** `requires` edges may be conditional on a goal, role or branch (D02), but nothing selected that role or
  branch; a route is a preference among eligible units, not a scope (§11).
- **Choice:** a plan is computed for a track declared in the contract, `[plan.tracks.<id>]`: the goal, the role or
  branch conditions that select conditional edges, the targets (unit ids or accepted outline item ids), outcome
  priorities and an optional route that only breaks ties. The command line selects `--track`, or `--outcome` for an
  ad-hoc track with the default goal; the contract names a default track; without a route the route step of the
  tie-break is skipped. Conditional edges whose condition does not hold for the track are dropped before the closure is
  built and before cycles are detected. Every plan explains itself: each step lists the targets that require it; a
  target that cannot be reached is reported with its blocking dependency path (a `gap`, a hard cycle, or a prerequisite
  excluded by `--verified-only`) and what resolving each blocker would make available, and the unaffected targets are
  still scheduled. A by-date plan counts a prerequisite shared by several targets once, and its feasibility report
  compares the longest chain of hard prerequisites with the weeks remaining.
- **Alternatives rejected:** (b) selected outcomes alone — nothing selects the role or branch of a conditional edge, so
  a cycle or gap in another branch blocks the plan; (c) a route as the selector — a route is a preference, not a scope.
- **Consequences:** a cycle or `gap` in another branch never breaks this track; the contract carries the track tables
  and a default track; unacknowledged proposals stay listed apart (D04); at M0 the computed track for one role is
  compared with the frozen curated route and every difference is explained by an edge, a tie-break or a missing
  declaration (design §15).
- **Reconsider if:** consumers find per-track declarations heavier than the plans they save.
- **Links:** design §9, §11, §15; spec [R14, R15, R17](../specs/azvedi.spec.md).
