# ADR 0003 — Graph, similarity and plans

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §9–§11. Blocks are accepted commitments; open questions stay in the design.

Plans are produced by code only, as pure functions of the graph, statuses, learner state, the contract and an explicit
planning date (§11). Further choices bound the graph those plans read — where it lives and how rich it is in v1 — the
place of similarity, where a model may propose but never decide, what a plan does with prerequisites a model proposed
and nobody acknowledged, what a plan is computed for and how it explains itself, and (D06–D09) the engine, the strength of a link and the forms people write.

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

<a id="d06"></a>
### D06 — A small graph of azvedi's own

Decision-ID: DEC-0003/D06 · Code: D-GRAPH-ENGINE

- **Scope:** what stands under the v1 graph of D02.
- **Premises:** design §9 left the choice to the start of work on plans; `alatyr` has its graph core built (order, conditions, cycles, a canonical dump) at
  version 0.0.0 with no release; the core of azvedi is stdlib-only (ADR [0005 D01](0005-packaging-attachment.md#d01)).
- **Choice:** `graph/` holds azvedi's own small graph on the standard library: closure, order, cycles, paths and the dump, no more than D02 needs.
- **Alternatives rejected:** (b) `alatyr` — the first release of azvedi would wait for another package and need an exception to the stdlib-only core.
- **Consequences:** some logic exists in both packages; declarations in the units and the contract do not depend on the engine, so a later move to `alatyr`
  changes no material.
- **Reconsider if:** `alatyr` has a release and azvedi needs more than D02 (claims, terms, impact of a change).
- **Links:** design §9; spec [R14](../specs/azvedi.spec.md).

<a id="d07"></a>
### D07 — Links of the prerequisites line order a plan, and their circles are no error

Decision-ID: DEC-0003/D07 · Code: D-PLAN-LINKS

- **Scope:** how strong a prerequisite is that stands only as a link in the prerequisites part of an article.
- **Premises:** on the reference 102 of 270 units have such a line, with 435 links to units, while 14 units declare prerequisites in `[plan]`; some links are
  references ("details are in …"), and the links form four circles over 15 units.
- **Choice:** a link of that part to a unit is a prerequisite of strength `text`: it adds the unit to the plan and puts it earlier. A circle that holds a `text`
  edge is not an error: inside it the `text` edges become preferences, and the plan names the circle. `[plan].prerequisites` is exact, strength `required`,
  and where `[plan]` exists the line of the text is not read.
- **Alternatives rejected:** (a) every link is required — no plan with one of the 15 units until the circles are gone; (b) every link is only a preference — a plan
  for an outcome would leave out what must be read before it.
- **Consequences:** plans work on the whole material at once; order inside a named circle is conditional; a reference link may add a unit that is not needed
  until the unit gets a plan. Only a circle of `required` edges is the hard cycle of D02.
- **Reconsider if:** most units have a plan.
- **Links:** design §5, §9; spec [R14, R15](../specs/azvedi.spec.md).

<a id="d08"></a>
### D08 — A list for the plain case, a table for the special one

Decision-ID: DEC-0003/D08 · Code: D-PREREQ-FORM

- **Scope:** how a unit's plan writes a prerequisite that is helpful but not necessary, or holds only for a role, goal or branch.
- **Premises:** `[plan].prerequisites` is a list of unit ids and cannot say either; 14 units use it.
- **Choice:** the list stays and means `required` for everybody. A special case is an entry `[[plan.prerequisite]]` with `unit`, `need` (`required` or `helpful`),
  an optional `when` (`goal`, `role`, `branch`; all named ones must hold for the track) and `asserted_by = "model-proposed"` until a human accepts it by deleting
  that key.
- **Alternatives rejected:** (b) entries only — fourteen files rewritten and the plain case longer; (c) nothing — routes by role cannot be expressed.
- **Consequences:** prerequisites may stand in two places of one table; a unit named in both is an error of `check`. Files written before stay valid.
- **Reconsider if:** entries become the usual form.
- **Links:** design §5, §9; spec [R14](../specs/azvedi.spec.md).

<a id="d09"></a>
### D09 — A track may name folders

Decision-ID: DEC-0003/D09 · Code: D-TRACK-FORM

- **Scope:** what the targets and the route of a track (D05) may name, and what is planned without a track.
- **Premises:** the reference's routes by role name whole sections, some of them not written yet; D05 allowed unit ids and outline items.
- **Choice:** an entry of `targets` and `route` is a unit id or a folder; a folder stands for every unit under it. An entry with no unit is a gap. Without
  `targets`, or without any track in the contract, the plan covers every unit.
- **Alternatives rejected:** (b) unit ids only — long lists to edit at every new unit.
- **Consequences:** a new unit in a named folder joins the plan by itself; a section that is not written shows as missing.
- **Reconsider if:** units join plans where nobody wanted them.
- **Links:** design §11; spec [R15](../specs/azvedi.spec.md).

<a id="d10"></a>
### D10 — One file for the learner's progress; the reader writes it, the commands read it

Decision-ID: DEC-0003/D10 · Code: D-LEARNER-STATE, D-PROGRESS-PLACE

- **Scope:** where the plans take the learner's progress from, and who writes it.
- **Premises:** the reader of the reference already keeps `state.json` (version 2: per unit `status`, `box`, `at`, `due`), and the learner's real progress is
  in the reader's copy. Two writers of one file would lose each other's changes.
- **Choice:** (a) the commands of azvedi only read the file; the one writer is the reader, the project's own or, once it is ported, `azvedi reader`
  ([0004 D07](0004-migration.md#d07)). Its path stands in the contract, `[plan].learner_state`; `--state` names another copy for one call. The reader records what
  the learner did. The ladder step is a pure function of the package, for the reader to use when it moves here.
  One file holds the progress of all units, by unit id; stages and prerequisites stay with the articles, goals and routes in `study.toml`, and the reader joins them.
- **Alternatives rejected:** (b) azvedi writes the file too — two writers; (c) a file of azvedi's own — the same progress kept twice;
  (d) the `README.toml` of each unit — a click would change the file of an article in git and could collide with the session that writes it, while progress belongs to the learner and
  not to the article; (e) `study.toml` — a program would rewrite the owner's settings and comments.
- **Consequences:** where the reader runs on another machine, its file has to be copied or named with `--state`. A project without the key gets plans without progress.
  Attempts (`{task, result, at, digest}`) are read when present; until a reader writes them no outcome counts as demonstrated.
- **Reconsider if:** a learner works without a reader, or several learners share one project.
- **Links:** design §11; spec [R16](../specs/azvedi.spec.md).

<a id="d11"></a>
### D11 — Two default times stand in for the units that declare none

Decision-ID: DEC-0003/D11 · Code: D-EFFORT

- **Scope:** the minutes a by-date plan counts for studying a unit and for one revision of it.
- **Premises:** a plan by weeks needs times; `effort_minutes` is optional and almost no unit of the reference has it; an effort is never guessed (spec R17.3).
- **Choice:** (a) two numbers of the contract, `[plan.effort]`: `study` and `revision`, in minutes. `effort_minutes` of a unit replaces `study` for it. They are the
  owner's statement and not a guess of the tool; without them the effort is unknown and reported so. The reference starts with 60 and 15.
- **Alternatives rejected:** (b) minutes from the number of words and a reading speed — formulas and code read differently, so it is precise only in looks;
  (c) `effort_minutes` alone — no plan until some 270 units are filled in.
- **Consequences:** long and short units count alike, so one week may be off while the whole is roughly right; the plan names how many units stand on a default.
- **Reconsider if:** the learner's real times differ from the defaults by a wide margin.
- **Links:** design §11; spec [R17](../specs/azvedi.spec.md).

<a id="d12"></a>
### D12 — Hours left over start the next target

Decision-ID: DEC-0003/D12 · Code: D-BYDATE-REST

- **Scope:** what a by-date plan does with weekly time that no covered target takes.
- **Premises:** a target is covered only when all it needs fits before the deadline ([D11](#d11), spec R17.2). With a near deadline the next target often does not fit whole, and the
  first trial left some four fifths of the weeks after the first empty.
- **Choice:** (a) the time left goes to the units of the first uncovered target that has material, in the study order, then of the next one. They are marked as begun for a target the
  deadline does not reach; the target stays uncovered.
- **Alternatives rejected:** (b) leaving the time empty — the learner has to plan it by hand.
- **Consequences:** some of what is studied reaches no target by the deadline. Covered targets and all revisions keep their place: the added units never push them out.
- **Reconsider if:** learners take the added units for a promise.
- **Links:** design §11; spec [R17](../specs/azvedi.spec.md).

<a id="d13"></a>
### D13 — The reader shows the declared tracks and asks for a self-check

Decision-ID: DEC-0003/D13 · Code: D-READER-ROUTES, D-READER-SELFCHECK

- **Scope:** where the reader's route tab takes the routes from, and how the learner records a result there.
- **Premises:** the reference's reader parses a hand-written page of routes, while `[plan.tracks.*]` now holds the same routes as data ([D09](#d09)). An outcome counts as
  demonstrated only by a completed attempt at the unit's current text (spec R17.4), and no reader records attempts yet.
- **Choice:** (a) the route tab shows the tracks of `study.toml` in the order `azvedi plan study` computes; the page of routes stays an ordinary article. (a) A button opens the self-check: the
  solution is hidden until the learner asks for it, then the learner says "done" or "to repeat". The answer is recorded as an attempt with the unit's digest and moves the date by the ladder. The plain
  mark "ready" stays; it moves the date and is no attempt.
- **Alternatives rejected:** porting the parser of the route page — two owners of one route; no route tab — the plan stays in the terminal; the plain mark alone — nothing would ever
  count as demonstrated.
- **Consequences:** the learner grades themselves; the record says so and claims no more.
- **Reconsider if:** learners mark "done" without trying the task.
- **Links:** design §11, §12; spec [R16, R17](../specs/azvedi.spec.md).
