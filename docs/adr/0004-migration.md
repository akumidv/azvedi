# ADR 0004 — Migration from the reference project

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §15. Blocks are accepted commitments; open questions stay in the design.

The first consumer is the reference project (`exam_preparing`); its corpus is the delta base (§2), and the package must
become its dependency without loss and without encoding anything specific to it. Five choices settle how the migration
treats the reference's in-flight authoring pilot, its existing unit text, its Python version, the order in which
the extras move, and the slice of capabilities built before the first stamp. The step order itself is owned by
design §15 and the implementation sequence of [initial-design](../design/initial-design.md).

<a id="d01"></a>
### D01 — Conclude the seven-stage pilot, then run the M0 pilot

Decision-ID: DEC-0004/D01 · Code: D-PILOT

- **Scope:** the reference's in-flight seven-stage authoring pilot and the pilot that tunes azvedi's defaults.
- **Premises:** the seven-stage pilot is in flight with two units at stage "cross-checked", two claim registers and no
  recorded decision (§2); azvedi's review is proportional (§7) and must not run in parallel with the staged method.
- **Choice:** conclude the seven-stage pilot with a written decision, then run the M0 pilot: first stamps of one
  re-authored unit per goal the reference supports (§15 step 4), with spend measured by level and kind (§13). The
  pilot run record is defined before the first stamp: per unit — goal, engines per level, review configuration
  (independence, passes), findings, spend by level and kind, wall and owner time, and a defect list adjudicated
  independently of the reviewers being compared. Authoring setups and review configurations (including one versus
  two passes) are compared on the same frozen inputs.
- **Alternatives rejected:** (b) abandon the seven-stage pilot now — its results would leave no record to weigh
  against the new method.
- **Consequences:** `pipeline/` is dropped from the layout until a pilot shows a staged tracker earns its upkeep (§3);
  a separate claim register stays optional (§8); token budgets and the second-pass default wait for M0 numbers; exact
  reference fixtures and owner-run parity evidence stay in the consumer, and the package's tests use synthetic
  fixtures; parity is defined on an unchanged fixture — outputs equal the baseline except the digest generation and
  the listed intentional deltas (route-cycle handling reports instead of dropping predecessors; status output gains
  derived ids) — and first stamps are tested separately on deliberately edited fixtures.
- **Reconsider if:** the written conclusion of the seven-stage pilot shows a stage that catches defects the
  proportional review misses.
- **Links:** design §2, §3, §7, §13, §15; spec [R20.2, R21](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — A contract marker map lets existing blocks satisfy the rubric

Decision-ID: DEC-0004/D02 · Code: D-RUBRIC-MAP

- **Scope:** how existing reference units are brought to the article rubric of §5 before their first stamp.
- **Premises:** existing units do not meet the rubric — 2 of 257 carry a self-check, 95 carry a goal-practice question
  block (§2, §5); markers are canonical ids mapped to surface text by the contract (§4).
- **Choice:** the contract declares a marker map through which existing blocks satisfy equivalent rubric parts;
  missing self-checks are written. The optional rubric part goal practice (`marker.practice`) lets the reference's
  goal-practice question blocks map without rewriting. The first stamp still follows an independent review of the
  whole unit.
- **Alternatives rejected:** (b) re-author every unit from the template — discards equivalent existing text and
  multiplies authoring cost across 257 units.
- **Consequences:** the rubric check reads rubric parts through marker ids and aliases, not fixed headings; the
  reference's Russian headings map in `study.toml`; self-check writing is the bulk of first-stamp authoring.
- **Reconsider if:** reviewers repeatedly find mapped blocks fail the rubric part they were mapped to.
- **Links:** design §4, §5, §15; spec [R2, R21.3](../specs/azvedi.spec.md).

<a id="d03"></a>
### D03 — Package floor Python 3.12

Decision-ID: DEC-0004/D03 · Code: D-PY-FLOOR

- **Scope:** the minimum Python version of the package and of code ported from the reference.
- **Premises:** the core needs no more than `tomllib` (3.11); the shared manifest's akmon dev pin v0.4.0 needs 3.12 and
  decides the project floor ([initial-design §3](../design/initial-design.md)); the reference requires ≥3.14 and uses
  PEP 758 `except` syntax in its reader (§2).
- **Choice:** the package floor is 3.12 (`requires-python = ">=3.12"`); the reader port is rewritten to 3.12 syntax.
- **Alternatives rejected:** (b) raise the floor to 3.14 like the reference — the core needs nothing past 3.12, and
  the only 3.14-specific code in the reference is the PEP 758 `except` form in its reader, which costs a few
  mechanical rewrites; a 3.14 floor would exclude consumers on the still-common 3.12–3.13 environments for that.
- **Consequences:** porting the reader includes rewriting PEP 758 forms (§12); the reference consumes a package whose
  floor is below its own.
- **Reconsider if:** the akmon dev pin moves to its own environment (the 3.11 engine floor may return), or a needed
  standard-library feature arrives only after 3.12.
- **Links:** design §2, §12; spec: no dedicated requirement (the floor is declared in `pyproject.toml`).

<a id="d04"></a>
### D04 — Reader and charts move last

Decision-ID: DEC-0004/D04 · Code: D-EXTRAS-ORDER

- **Scope:** where the reader and charts extras sit in the migration order.
- **Premises:** the extras hold the most consumer-specific code (§1); the core must not depend on an extra, so the
  ladder and route ordering move from the reader into `plan/` (§3); the reader port needs a syntax rewrite, a declared
  `pydantic` and an asset policy (§12).
- **Choice:** reader and charts move after the core is in use, after the harness wrappers and the `AGENTS.md` method
  split — or stay in the reference until a second consumer needs them.
- **Alternatives rejected:** (b) the superseded order, extras (M3) before wrappers (M4) — spends migration effort on
  consumer-specific code before the trust loop is in use.
- **Consequences:** §15 step 7 lists extras after wrappers and the method split; plans in v1 run without the reader.
- **Reconsider if:** a second consumer needs the reader or charts before the core migration finishes.
- **Links:** design §1, §3, §12, §15; spec: no dedicated requirement (the extras are outside the v1 specification).

<a id="d05"></a>
### D05 — The M0 slice: first stamps at the coarsest scale, then refinement

Decision-ID: DEC-0004/D05 · Code: D-M0-SLICE

- **Scope:** which capabilities are built before the first stamps of the M0 pilot (D01), which refine them before M0
  closes, and which wait until after.
- **Premises:** the trust loop has never run on the reference (§2); every capability built before it runs is surface
  no stamp has exercised; budgets need measured numbers, which only recorded spend supplies; the extras already move
  last (D04); the akmon rule "reach a result at the coarsest scale, then refine".
- **Choice:** the first stamps come at the coarsest scale that can stamp: one engine, the `full` and `pre-check`
  modes, run records, the E5 sandbox, the spend block and the skeleton pack — no budgets and no coverage command —
  with the pilot run record defined first. Then refinement: the `change`, `evidence`, `editorial` and `upgrade` modes
  with snapshots and the impact set; budgets with reservation and escalation, sized from the spend the first stamps
  recorded; the outline packs, the basis-mapping coverage and outline acceptance. Then the study and author plans.
  Refinement and plans close M0. After M0: the by-date plan, attachment and wrappers, measurement adapters, the
  similarity port and decision adapter (including similarity-assisted coverage mapping), the method split, the
  extras, the version pin and shim removal.
- **Alternatives rejected:** (b) the previous slice — every review mode, budgets and coverage before the first stamp
  — builds surface no stamp has exercised and sets budgets without measured numbers; (c) the earlier order —
  attachment, the similarity adapter, measurement adapters and full coverage before the first stamp — builds untested
  surface before the trust loop has run once.
- **Consequences:** design §15 and the backlog order follow the slice; a stamped unit that changes before refinement
  is re-reviewed in `full`; a pilot unit whose theme has no accepted outline carries a skeleton without an outline
  item id; coverage before M0 closes is mechanical basis mapping only
  ([0007 D01](0007-scope-and-review-independence.md#d01)); requirements of deferred capabilities move to the later
  steps.
- **Reconsider if:** the first stamps need a capability the slice defers.
- **Links:** design §15; spec: see design §15.

<a id="d06"></a>
### D06 — An authoring slice, version 0.1, comes before the rest of M0

Decision-ID: DEC-0004/D06 · Code: D-A17-FAST

- **Scope:** what is built first inside the M0 slice (D05), so that writing in the reference resumes early.
- **Premises:** new units are drafts until they are stamped, so writing them needs structure and mechanical checks but
  no review engine; the reference has 314 unwritten subtopics in its plan; its discovery is expressible as contract
  data.
- **Choice:** version 0.1 holds the `study.toml` contract with discovery and markers, `azvedi status` (declared
  states, no digest), `azvedi check` (rubric parts, status line, prerequisites, links and anchors, claim markers), the
  unit template and the author's instruction. The schemas of `study.toml` and of the skeleton come first and are
  accepted by the owner; every other record schema comes with the step that reads it. The order of D05 then continues.
  `[check].rubric = "with-skeleton"` (default `all`) limits the rubric failure to units that have a `brief.md`; other
  units are counted, and `[check].legacy_units`
  lists them, so that a new unit without a `brief.md` fails. The self-check is a part of its own, "## Проверь себя" in the reference, with its answer in
  `solution.md`; the reference's frequent-questions block is goal practice: it stresses the important points and turns
  the material to another angle. The skeleton may name `author_family`, the family that writes the text, so that a
  later review's independence rests on a recorded fact and not on the contract's assumed family (ADR 0001 D05, D07).
- **Alternatives rejected:** (b) the D05 order unchanged — the first usable result waits for the review driver;
  (c) writing with the reference's tools meanwhile — new units would be reworked to the rubric later.
- **Consequences:** units written with 0.1 stay `draft` until the stamp path exists; evidence is planned in the skeleton
  but no gate checks it yet; the scenarios 0.1 covers turn green early, the rest stay with their steps.
- **Reconsider if:** drafts written with 0.1 need rework at their first stamp.
- **Links:** design §4, §5, §15; spec [R1–R3, R13, R29](../specs/azvedi.spec.md).

<a id="d07"></a>
### D07 — The reader moves into the package before the first release

Decision-ID: DEC-0004/D07 · Code: D-NEXT-RELEASE, D-READER-PORT

- **Scope:** when the reference's reader moves, in which steps, and what is left behind. Ends the "stay in the reference" half of [D04](#d04) for the reader; charts keep D04.
- **Premises:** plans, revisions and stamps are built, but the learner sees them only in a terminal. The reference's reader parses its own folders and routes, so no other project can use it. It
  serves charts from the origin that also takes writes, and reads a damaged progress file as an empty one.
- **Choice:** the reader is ported as the extra `reader` and enters the first release. Five steps, each leaving something that works: (1) a read-only `azvedi reader` for any project with a
  `study.toml`; (2) article states, computed in the same process; (3) progress; (4) plans and the self-check; (5) offline use, the container and the replacement of the reference's reader. The old
  reader works until step 5. Units, titles and the hidden solution come from the contract; no folder name of a project is in the code. Mermaid and Plotly ship inside the package, so that
  the reader needs no network.
- **Alternatives rejected:** a release without the reader, the port after it — quicker, but two releases and a consumer without a way to mark what was studied.
- **Consequences:** about 8 MB of vendored JavaScript in the wheel. The reference's import of `[x]` marks as progress is not ported: there a mark means that the article is written.
- **Reconsider if:** the vendored files make the package a burden for consumers that use only the core; then they become a package of their own.
- **Links:** design §12; spec [R56](../specs/azvedi.spec.md).
