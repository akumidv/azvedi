# The graph in the pipeline — build, update, and declaration discipline

> **Superseded as current truth by [azvedi.md](azvedi.md).** Kept as research and rationale; where it disagrees with azvedi.md, azvedi.md wins.

Status: **design draft for the owner's decision.** Companion to
[study-graph.md](study-graph.md) (the ontology and graph model) and
[declaration-forms.md](declaration-forms.md) (how concepts and computed material are declared).
Nothing here is implemented. Every recommendation below is a *draft position*, not a decision;
the open decisions (§D) are the owner's. Read with [initial-design.md](initial-design.md)
(§2 prepare → check → stamp, §3 commands and stdlib core, §5 migration, §6 plans) and the
[project review of 2026-12-06](../review/2026-12-06-project-review.md) (fingerprint mechanics,
gaps A10–A16; plan gaps A2–A7).

**What this draft adds.** study-graph.md fixes the model and the artifact; declaration-forms.md
fixes the writing surface. Neither says *who builds the graph and when*, *how a stamp binds to
it*, *how an update flows through it*, or *how the three staleness axes differ*. This companion
answers those, and consolidates the declaration discipline into one cookbook (§C).

**Standing constraint (owner): material is not all computed.** Purely descriptive
topics — no program, no formula — are first-class. Every mechanical layer here is
**claim-type-relative**: the [learning method](learning-method.md) describes the applicable support paths; `value`/`computed_by` are
optional kinds, absent for descriptive units; a check that demands a generator for a descriptive
claim is a defect, not a gate. Coverage metrics never penalise the absence of computed evidence.

**Migration constraint (study-graph §8, initial-design §5).** A declaration lives *inside* the
reviewed digest (D-PREREQ-FORM). Adding one changes the fingerprint, so declarations arrive
**when material is written or intentionally re-reviewed, never as a bulk pass**. The graph must
be useful from what the corpus already states, before any file is edited. Legacy `rev` parity is
preserved bit-for-bit.

---

## A. The graph inside prepare → check → stamp

### A.1 The graph is a pure projection, never a second truth

Inputs include the tree, unit contents, vocabulary, rules map, marker map, source registry and
any source-copy identities used for extraction. Material and learner statuses are separate consumer inputs. Outputs: sorted
`nodes.jsonl` / `edges.jsonl` + `report.json` (study-graph §4). Rule 1 (derived, never hand-edited)
means the build reads **content**, not stamp verdicts. There is no cycle:

```text
content → graph → review → stamp → status compares
```

The graph fingerprint covers every extraction input, including schema and builder semantics. A stamp binds
the scope and evidence accepted in review (§A.4). The build leaves the corpus untouched.

### A.2 Who writes the artifact, and when (D-BUILD-TRIGGER, D-GRAPH-VERB)

study-graph §4 says recurring checks "offer and never write". That holds for `verify` / `status`.
But the artifact is committed project state (D-GRAPH-STATE = yes), so something must write it.
Draft position:

- **`check`** (stdlib core) builds and writes the graph as a build product — not a corpus edit.
  Relation integrity joins the existing link / term / anchor / key checks (study-graph §6).
- **`verify` / `status`** only report a stale graph and print what to rebuild; they write nothing.
- A standalone **`azvedi graph build`** serves the reader, the planner, and on-demand rebuilds
  (D-GRAPH-VERB: a separate verb vs a `check` subcommand — open).

**Full build always, not incremental.** At the measured scale (study-graph §4: a few thousand
nodes, tens of thousands of edges, linear stdlib traversals) a full build is cheap and
deterministic. "Two scales, one graph" (study-graph §3): the document-scoped and reader-scoped
views are *projections* of the one full artifact, never separate builds. Byte-stability (§4) is
what makes the artifact diff a usable review surface for relations.

**Where the code lives.** `src/azvedi/graph/`, stdlib-only core, next to `plan/` and `checks/`
(study-graph §4); the orchestration that ties it to prepare → check → stamp lives in `pipeline/`.
`check`, `status`, `verify`, `plan` run before any extra is installed (initial-design §3).

### A.3 Three staleness axes (the key new distinction)

The design knows one axis today: content digest ≠ stamp digest → "changed after review"
(initial-design §2.6). study-graph §4 adds a second: corpus fingerprint ≠ the graph's bound
fingerprint → "stale graph". A **third** is missing from both documents and is load-bearing:

| Axis | Compared | Derived state | Action |
|---|---|---|---|
| Content | unit digest vs stamp digest | "changed after review" | editorial / substantive triage (§B) |
| Graph | current extraction inputs vs graph input fingerprint | "stale graph" | rebuild offered, never auto-written |
| **Check-input** | vocabulary / rules map / marker map / ontology version vs the digests recorded in the stamp | **"checks stale"** | re-run mechanical checks, **not** content review |

Why the third axis is necessary: admitting a new alias to the vocabulary changes recognition, so
a "term used, never defined" gap can appear or disappear at an **unchanged** content digest; a
rules-map policy change flips the D-GATE blocking decision. The stamp must therefore bind the
digests of its check inputs (**D-STAMP-INPUTS**), so `status` derives "checks stale" separately
from "changed after review". This preserves the migration constraint (no fingerprint moves on
legacy material) while keeping the gates honest.

A vocabulary admission does **not** reopen content review automatically (**D-VOCAB-REOPEN**): it
re-runs the mechanical checks; only a newly blocking gap surfaces for the owner's triage. The
content fingerprint is untouched, so no stamped material silently becomes "changed after review".

### A.4 Stamp scope = a node set (D-STAMP-NODESET)

study-graph §5 promises: "the stamp's scope becomes a node set, and 'plus its dependants' becomes
a computation." Made concrete: the stamp record binds, on top of the covered paths (review A12)
and evidence identifiers (review A14):

- the **reviewed claim-id set** (or a node-set hash) accepted in the review report;
- the **check-input digests** of §A.3 (vocabulary, rules map, marker map, ontology version).

The coverage gate (review A16: `diff ⊆ reviewed hunks`) gains a graph companion: the claims
touched by the current diff must be ⊆ reviewed ∪ editorial-classified. Compare accepted and current graph slices so removed or rebound support stays visible. Follow evidence and
definition dependencies to propose claim rechecks. Follow hard prerequisites to identify affected routes. A
curriculum dependency alone does not invalidate a claim. The full changed scope still needs review coverage
when a key claim is unmarked. Expand to whole-unit review if the affected teaching cannot be bounded.

### A.5 Where graph checks gate (mapping study-graph §7 onto the pipeline)

| Check | Stage | Severity |
|---|---|---|
| unknown kind / relation / origin, wrong endpoints, edge without support, inferred without quote | build | rejected, counted — never silent |
| `requires` cycle; dangling `requires` (a `gap` end) | build, `check`, `verify`, plan build | blocking for the plan / that unit's place in a route |
| term used, never defined | `check`, review brief | blocking for a stamp **relative to the theme's vocabulary policy** (declaration-forms B.5 / D-GATE) |
| claim without `supported_by` | review | blocking for a stamp, **claim-type-relative**: the reviewer checks scope and support in the relevant evidence form. A quote match can establish a locator |
| unreachable unit; no entry; multiple components; term defined after use | `check` / plan build | warning (blocking for the route that should hold it) |
| coverage, hub list, longest chain, dependants, share of `inferred` | report, `check` | report only; thresholds set by the owner after the first real build (D-CONNECT-GATE) |

The gate is **policy-relative** (vocabulary policy per theme) and **claim-type-relative**
(descriptive vs computed). An absolute gate would make the fifteen themes that keep no glossary
by rule never stampable, and would fail purely descriptive material — both are defects, not gates.

### A.6 Plan and reader freshness contract

A plan is a pure function of the current graph, material statuses, learner state, selected outcomes, route
conditions, planning date, effort estimates and time constraints (initial-design §6).

- `plan` **refuses** to build on a stale graph (offers a rebuild); it never derives dates from a
  fiction (study-graph §8.4). Where prerequisites are unknown, the plan reports uncertainty. Tree order
  and `leads_to` aid browsing.
- The **frontier** contains units whose active hard prerequisites have been satisfied under the selected goal
  and material policy. A missing hard prerequisite blocks the branch. A draft is flagged in ordinary study and
  blocks only under a verified-only policy.
- The reader reads a scoped projection of the *same* artifact the plan reads, so the two cannot
  disagree (study-graph §6).

---

## B. The material update flow

One flow converges the three ways a stamped unit can change.

1. **Edit** → the unit digest changes, **or** an evidence identifier changes at the same digest
   (review A14), **or** a computed reverse-edge mismatch appears (declaration-forms C.5).
2. `status` derives "changed after review"; `check` rebuilds the graph.
3. Compare the accepted and current graphs to show affected claims and routes before classification (§A.4).
4. The human classifies **editorial vs substantive per changed claim**, with the named dependant
   set in hand (initial-design §2 "Editorial and substantive changes"):
   - *editorial* — a content-identical move / rename (review A11), a typo, a formatting change →
     `restamp` binds the new revision, evidence reused for unchanged claims;
   - *substantive* — a definition boundary, assumption, sign, unit, worked answer, or observation
     condition changed → recheck the changed claims **plus dependants** → focused independent
     review → `stamp`.
5. **Reverse edges (no text change)** — three paths, one triage:
   - a generator edit changes the digest (code sits inside the fingerprint) → substantive path;
   - a regenerated output alone changes the produced value → C.5 mismatch reopens the specific
     claims that quote it;
   - an evidence-identifier change (A14) reopens the linked claim at the same text digest.
   All three: a named claim set, **automatic in detection, human in decision** (study-graph §10 —
   the graph never decides editorial/substantive).
6. **Vocabulary / rules-map change** → the check-input axis (§A.3) → re-run mechanical checks, not
   content review; a newly blocking gap → owner triage.
7. **Gap → node transition (review G6).** When unwritten material is written, the `gap` node
   resolves to a real node and the edges that pointed at it rebind. This is a graph change with
   **no digest change of the depending unit**. Draft position (**D-GAP-RESOLVE**): the resolution
   is recorded in the report. A resolved prerequisite unblocks the route when the selected policy allows it.
   If the new target supplies or changes claim evidence, compare with the accepted support and triage the claim.
8. **Ontology drift.** The ontology version is a package input; a pin bump (`update`) can change
   the schema → rebuild, and `verify` reports ontology drift. This rides the akmon-style
   `update` flow (initial-design §3).

**The artifact diff is the review surface for relations.** Because the graph is committed
(D-GRAPH-STATE) and byte-stable, the diff of `edges.jsonl` shows a real relation change under no
noise — the cheap review surface study-graph §4 asks for. A build that churns buries the change.

---

## C. Declaration cookbook — how to write the entities that enter the graph

Consolidates "how to correctly state terms and entities in documents" per node kind. Carrier and
form come from declaration-forms A/B/C and study-graph §3.1; this table is the authoring quick
reference. The corpus forms cited are measured facts about the reference corpus, abstracted.

### C.1 Per-kind carrier and form

| Kind | Carrier in the document | Form | Origin | Declared vs derived |
|---|---|---|---|---|
| `unit` | H1 + folder | the dotted address the material prints (`02.03`), existing resolver; **path ≠ id** | source | declared by existence |
| `section` / `theme` | rules map | path / rules key | author | declared in the rules map |
| `outcome` | the `> Зачем спрашивают…` blockquote | stable anchor (A.2 / B.7); interim `unit-id#outcome` until declared | author | declared |
| `term` | vocabulary entry + the `## Термины` line | `- **term** [перевод] — определение` + anchor; an import line for a cross-domain vocabulary | author admits | identity declared; alias set exact-after-normalisation |
| `rule` | a formula / scoped statement | declared anchor (B.7); conditions kept next to the rule | author | declared — the new surface; today a formula has no address |
| `claim` | a key claim | stable anchor; `claim id = unit + anchor`; locator resolved at build | author | the key-claim test decides nodehood |
| `source` | code span / link label | `scheme:identifier` (existing grammar, 0 malformed in the corpus) | source | declared; the nearby role word is an attribute |
| `artifact` | companion link | its path (`*.py`, data file, chart page) | source | declared by existence |
| `value` | the stated number + `## Как проверено` | anchor + binding: generator, inputs + hash, seed, version, tolerance, kind (C.2) | source | **optional kind** — descriptive units report N/A |
| `gap` | nowhere | derived from an unresolved reference; surface text + mention count | inferred | **never written** (rule 4) |

### C.2 What is NOT declared (derived edges)

`uses` (recognition), `defines` (parsed from the term section), `states` (article structure),
`supported_by` (the author declares the locator; the edge is derived), `computed_by` (from the
binding), `leads_to` (navigation links), `duplicate_of` (a check proposes, a human decides).
Only **`requires`** is author-declared ordering — the prerequisite block, inside the reviewed
digest (D-PREREQ-FORM). `variant_of` is author-declared with its domain context.

### C.3 The eight discipline rules

1. **Every declared id comes from a printed fact, a registry entry, or a path — never
   model-invented** (rule 2). A model may propose a name; it stays a proposal, never a key, until
   a human admits it to the vocabulary.
2. **A declaration lives inside the reviewed digest** (D-PREREQ-FORM). An edge a reviewer must see
   cannot sit in excluded metadata — the precedent is that the status line is excluded from the
   fingerprint while reviewed prose is not. Consequence: adding a declaration changes the
   fingerprint, so it arrives on write / re-review, never as a bulk pass (§8).
3. **Anchor = identity; locator = position**, resolved at build (A.2). A positional locator
   (heading text, line number) is never an id: it drifts on any edit and churns the graph and the
   blast radius (review G2).
4. **One owner per fact.** The vocabulary owns term identity; the rules map owns policy; the
   marker map owns block discovery; the contract owns language.
5. **Legacy / anchorless units get a provisional `source`-origin id** derived deterministically
   from the printed name / address, upgradeable to a declared anchor on re-review. An ambiguous
   provisional name resolves to neither and is reported.
6. **The marker map is a set per role, data not parser logic** (A.3), language-independent. A
   parser keyed to one string silently loses half the layer — measured: one role stated under two
   disjoint labels plus a third at section level.
7. **Facets and labels are attributes, never edges** (`Горизонт`, `Классы активов`, source role
   words) — study-graph §9.1 "what is not order".
8. **Descriptive material is first-class.** No `value` / `computed_by` is demanded; the
   reviewer examines the applicable support. Computed checks are inapplicable when the unit has no computed results.

### C.4 Do / Don't

| ✗ Don't | ✓ Do |
|---|---|
| invent an anchor that is not printed or admitted → a phantom key | provisional `source`-origin id from the printed name; upgrade on re-review |
| put prerequisites in excluded metadata → the reviewer cannot see the edge | in-article prerequisite block inside the digest |
| key the parser to one marker string → lose half the layer | a declared set of markers per role |
| fuzzy-merge aliases differing by a letter → merge two different things | exact-after-normalisation; ambiguity reported, never picked |
| require evidence appropriate to a descriptive claim | inspect the source, interpretation or observation that supports the claim |
| use a positional locator as an id → churn on every edit | a declared anchor; locator resolved at build |

---

## D. Open decisions (owner)

New decisions this companion surfaces. They do not close the existing D-* of
[declaration-forms.md](declaration-forms.md) (D-ANCHOR, D-VOCAB, D-DOMAIN, D-CASEFOLD, D-RECOG,
D-GATE, D-TOL, D-SERIES, D-REPRO-CADENCE, D-EVID-ID) or [study-graph.md](study-graph.md) §11;
they extend the pipeline linkage.

| Code | Question | Draft position |
|---|---|---|
| D-BUILD-TRIGGER | who writes the graph artifact, and when | `check` builds and writes; `verify` / `status` only offer a rebuild |
| D-GRAPH-VERB | a standalone `azvedi graph build` vs a `check` subcommand | a separate verb for reader / plan / on-demand; `check` also builds |
| D-STAMP-INPUTS | does the stamp bind vocabulary / rules-map / marker-map / ontology digests | yes → a third "checks stale" axis, separate from "changed after review" |
| D-VOCAB-REOPEN | effect of a vocabulary admission on existing stamps | re-run mechanical checks, not content review; a newly blocking gap → triage |
| D-STAMP-NODESET | does the stamp store a reviewed claim-id set / node-set hash | yes → the graph companion of the coverage gate (A16) |
| D-GAP-RESOLVE | gap → node rebinding: reopen dependants? | refresh the affected route and triage changed evidence bindings |

**D-ANCHOR still requires verifying the reader stack at M0** before the anchor syntax is pinned
(declaration-forms A.2). Nothing in this companion picks it.

---

## E. What this draft does not decide

- It does not close the editorial/substantive crack (study-graph §5 / §10): the graph computes the
  blast radius; the human classifies. Anchors make the radius stable, not the judgment mechanical.
- It does not require declarations on legacy material (migration §8): the build works from what
  the corpus already states, with no fingerprint moves.
- It does not make computed evidence mandatory for descriptive units (standing constraint).
- It does not pick the anchor syntax before the reader stack is verified (D-ANCHOR, M0).
- It does not set connectivity thresholds (D-CONNECT-GATE): those come from the owner after the
  first real build produces its own baseline.
- It does not resolve the plan-spec gaps A2–A7 or the fingerprint gaps A10–A16; it supplies the
  graph object and the pipeline linkage they operate on, not their answers.
