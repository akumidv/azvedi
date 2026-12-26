# Project review — azvedi (whole project, design stage)

> **Point-in-time review — archived snapshot, not a living document.**
> Date: **2026-12-06** · Model: **qwen4-max@d4fed4b7** (Qwen Code CLI 0.29.4) ·
> Commit: **885436c** (`main`, working tree clean) · Scope: every tracked file — code, manifest,
> design doc, README, AGENTS.md, akmon/CI/harness configuration. Analysis only; no files were
> edited by the review. Findings below are rulings at this commit; later changes may supersede them.

## Verification (all green)

| Check | Result |
|---|---|
| `uv run pytest` | 2 passed |
| `uv run ruff check .` / `ruff format --check .` | clean / 13 files already formatted |
| `uv lock --check` | lock consistent with pyproject |
| `uv run akmon sync --check` | all generated files up-to-date |
| `uv run akmon verify --strict` | exit 0 |
| `uv build` | wheel + sdist build successfully (verification `dist/` removed afterwards) |

## Findings

### F1 · Important · CI runs neither tests nor lint

`.github/workflows/akmon.yml` runs only `akmon sync --check` and `akmon verify --strict`.
Verified against the installed akmon: `verify` checks attachment integrity (layout, hooks,
routing, record); `[test].runner` is used only by `init`/release; the `git-commit-guard` hook
does not run tests. Consequence: a commit that breaks tests or ruff passes CI. AGENTS.md
declares "pre-commit (tests mandatory)", but that is local discipline, not a gate.
Recommendation: add `uv run pytest` and `uv run akmon check` (or `uv run ruff check .` +
`ruff format --check .`) steps to the workflow; optionally `uv lock --check`.

### F2 · Medium · Stale backlog

`_aitna/TASKS.md`: both entries are `active` although factually done:

- A1 "classify archetype and language" — AGENTS.md already states `package / python`,
  `_aitna/.akmon.toml` records `attached_archetype = "package/python"`, the python profile is imported.
- C1 "pin the test runner" — `[test].runner = "uv run pytest"` is recorded; design §8 fixes this
  as done on 2026-12-05.

Per the backlog's own format, finished entries move to `TASKS_ARCHIVE.md` (the file does not exist yet).

### F3 · Low · The version lives in three places

`pyproject.toml` (`version = "0.0.0"`), `src/azvedi/__init__.py` (`__version__`) and the literal in
`tests/test_package.py`. This contradicts the "one owner per fact" guardrail and risks drift at
M6/release. Option: hatchling dynamic version (`[tool.hatch.version] path = "src/azvedi/__init__.py"`),
with the test comparing against `importlib.metadata.version("azvedi")` instead of a literal.

### F4 · Low · The stdlib-core test is weaker than the contract it guards

`test_core_is_importable_without_extras` checks a fixed banned set against `sys.modules`.
It (a) cannot catch a new third-party dependency outside the list (e.g. `requests`) and
(b) depends on test order/plugins — a foreign import gives a false failure. Adequate for an
empty package, but by M2, when core code lands, the D-CORE-STDLIB contract should be checked
by an isolated subprocess import with `sys.modules` compared against the stdlib.

## What is good

- The honest status is consistent everywhere: "design stage, nothing implemented" in README,
  AGENTS.md, pyproject, `__init__.py` and the design doc; no discrepancies found between them
  (the 3.12 floor and its rationale, roadmap M0–M7, the package/project boundary — identical throughout).
- The "no topic content and no state in the package" boundary holds: empty package,
  `dependencies = []`, extras only planned.
- akmon is pinned by git tag, and `uv.lock` additionally fixes commit `111f850` — reproducible
  on any machine and in CI.
- Harness wrappers (`CLAUDE.md`, `GEMINI.md`, copilot-instructions) are thin pointers to
  AGENTS.md, as the single-entry-point rule requires; their currency is confirmed by `sync --check`.
- Secrets: `.gitignore` covers `*.env` with the example exception; no secrets in the repository.

## Not reviewed

- The private reference repository (not accessible) — M0–M7 parity cannot be checked, only the
  recorded intentions.
- The internals of akmon itself and its generated skills — only the integration was verified
  (sync/verify).
- The pedagogical part of the design (article rubric, pilot) — outside code-review scope.

## Recommendation

Order of action: F1 (add tests/lint to CI — the only real risk), then F2 (archive A1/C1).
F3–F4 — schedule for M2/M6; they block nothing today.

---

## Design analysis (conceptual review)

Same date, model and commit as the banner above. Analysis of the idea itself — the trust
pipeline, plan formation, evidence rules and the attachment contract — as recorded in
`docs/design/initial-design.md`, README and AGENTS.md. The method's source is abstracted here
to "the reference project"; its content is out of scope for a public review.

### Core idea

azvedi transfers engineering trust discipline (code review, CI, content hashing, reproducible
builds) onto personal study material. The central formula: **the method lives in the package,
the subject lives in the project; everything load-bearing is deterministic, and an LLM is
admitted only to work whose result is checkable.** The `verified` status is derived by the
tool, not asserted; plans are computed by code, not composed by a model. One principle runs
through every subsystem and gives the design its coherence.

### Trust pipeline: prepare → check → stamp

- **Fingerprint instead of trust-on-word.** Only the tool stamps, storing date, engine, report
  and the fingerprint of the accepted revision; "changed after review" is derived from a
  mismatch. Trust becomes auditable, like a build artifact with a hash.
- **Independent review by a different model family in a clean context** guards against author
  self-confirmation — a four-eyes principle. "Key claim" is defined operationally: a claim
  whose change would change what the learner understands, answers, calculates or does. A good
  proportionality criterion for review effort.
- **An evidence change reopens the linked claim even at an unchanged text digest** — a
  non-obvious, correct decision: trust binds to the versions of the supporting inputs, not
  only to the text.
- **Fingerprint parity as a hard migration constraint.** The legacy `rev` has quirks (a
  heading becoming plain text did not change it), and the design requires preserving them
  bit-for-bit, otherwise all verified material silently degrades. A consciously accepted
  permanent debt: two digest generations coexist, and refactoring the algorithm is constrained
  forever.

**The finest point is the editorial/substantive boundary.** A formally editorial fix (typo,
formatting) retains the stamp; a substantive one reopens review. But classification remains a
judgment: dropping a "not" is editorial in form, substantive in effect. The design acknowledges
the risk ("use substantive review when the editor cannot confidently classify") and requires an
exact diff bound to the new revision, yet a human/LLM triages that diff — the residual risk is
not mechanically closed. This is the main crack in "a status you can't lie to".

### Plans: code only

The split "LLM prepares inputs (skeleton, prerequisites, weights — human-reviewed); code chooses
order and dates" is architecturally sound: reproducible, testable, independent of model whims.
But the algorithms are specified unevenly:

- **study** — topological order by prerequisites, cut by hours per week, `--prefer-verified`
  (drafts after verified ones only where prerequisites tie). Unspecified: where the per-unit
  effort estimate comes from, and what the sort does with cycles.
- **revision** — a fixed interval ladder, boxes, overdue → to-repeat → ready. Explicitly "does
  not learn from answers": no adaptive scheduling. A conscious simplification — transparent,
  no cold start; the cost is that intervals never adapt to real forgetting and all marking
  burden sits on the learner.
- **preparation by date** — backwards from the deadline: coverage → oral answers → last-week
  revision. **Behaviour under an infeasible deadline is unspecified** (coverage does not fit):
  cut by weight, warn, shift? This is the main scenario for the goal kind, and a degradation
  strategy matters more here than in the other plans.
- **author plan** — what is still unwritten; exists as a hand-kept file, rebuilding from the
  tree is design-only.

General observation: plan quality = prerequisite-graph quality + effort estimates. Both inputs
are LLM-extracted and human-reviewed; the design fixes responsibility but does not say how the
graph is maintained as material grows (drift, cycles, granularity).

### Evidence

The "original unavailable" hierarchy is a small epistemology: an identifiable copy of the needed
version → an accessible source supporting the precise claim → several independent weaker sources
→ narrow or drop the wording. The rule **"retellings of the same underlying evidence count as
one line of support"** is genuinely strong: it closes the typical LLM error "five rewrites =
five confirmations". Offline review when local evidence covers the outcome removes the network
dependency of stamping.

### Contract & attachment

- `study.toml` (human-written) is separate from `.azvedi.toml` (tool-written record): "what is
  studied" vs "how it is attached"; one fact, one owner (themes only in the rules map).
- Materialising the method texts plus a managed block in AGENTS.md solves the real problem that
  a committed import cannot point into a versioned virtual environment.
- **No model names in the method, only kinds of work**; the model table lives in the consumer
  contract. The method outlives model generations — strategically right for a long-lived
  personal system.
- The reader is local-first: one browser, no external database, state in the project; extras
  never pollute the stdlib core. The "no state in the package" boundary holds consistently.

### What the other documents show

The dev layer is thin: roles point at the akmon standard, the release and stats-digest skills
point at their installed source, memory is empty. A conceptual rhyme: azvedi practises what it
preaches — owner authority (the assistant drafts, the owner decides), independent review,
tier-based delegation, token accounting by role. `prepare → check → stamp` mirrors the standard's
design/code/review flows; the token-counting pilot mirrors the stats digest. The design insists
only the attachment model is borrowed — formally true, but the pattern "deterministic tool +
checkable LLM work + owner decision" is shared by both layers. A strength: the method is
exercised by the very process that builds it.

### Risks & open questions

1. **Generalisation is untested.** The method was worked out in a single reference project; v1
   has one audience profile. The M0 pilot (compare authors, compare review passes) exists
   precisely for this — but has not been run. The project's main uncertainty, honestly recorded.
2. **The editorial/substantive classifier** — residual risk of a silent stamp on a substantive
   change (above).
3. **Underspecified plan edges**: infeasible deadline, effort estimates, prerequisite cycles,
   graph maintenance.
4. **The fixed ladder does not adapt** — a conscious trade-off, worth checking in the pilot.
5. **Legacy fingerprint parity** — a permanent constraint on digest refactoring.
6. **Review cost**: one independent review per unit; the pilot must show whether "economical
   author + one review" suffices.
7. **Everything is design-only**: the gap between design and reference code is closed by the
   staged, parity-checked migration — the right order, but so far an intention, not a fact.

### Assessment

The design is internally consistent; the load-bearing decisions (determinism of status and
plans, evidence matched to claim type, parity before removal) are sound and reinforce each
other. The weakness is not in the architecture but in the underspecified algorithm edges and
the unrun pilot. An unusual discipline for such projects: do not freeze a process that is still
changing, and measure cost before choosing defaults.

---

## Deep analysis: generation economics and plan algorithms

Same date, model and commit as the banner above. Continues the design analysis with the
economics of generation/review and the plan algorithms (deadline, effort, cycles). Analysis
only; the design doc was not edited. The method's source is abstracted to "the reference
project". The spec gaps below are recorded as A2–A7 in `_aitna/TASKS.md`; all are owner
decisions — this analysis drafts, the owner decides.

### Economics of generation & review

**The objective function in the design is already right.** The pilot counts not the author's
cost but the full cost of an accepted unit: author + review + rework + owner time, over all
attempts including blocked and rejected ones. This is the key difference from naive economy
("pick a cheaper model"): a cheap author can make review and rework more expensive, and the
design names the revisit signals directly — "economical drafting repeatedly loses conditions,
review turns into rewriting, measured total cost rises".

Mechanics worth separating:

1. **Independence is paid per unit.** A clean context means the reviewer re-reads the material
   and evidence every time — no amortisation. A second pass roughly doubles that cost; the
   pilot's "1 vs 2 passes" is the right experiment. But the sample is three short briefs per
   task type, paired cases are reviewed individually, and the design honestly forbids
   extrapolation ("do not estimate a corpus-wide defect rate or savings"). Practical
   consequence: the pilot's decision is a direction, not a measurement; re-check the default
   on the first real batch.
2. **A cheap author loses conditions silently.** It does not know it lost a condition —
   detection sits entirely with the reviewer (rubric + self-check + key claims). So
   cheap-default is safe only while the reviewer's detection rate is high; the pilot measures
   exactly "missed key defects" — the right metric. Escalation "on signal, not prestige" (a
   specialist for a named hard decision) is economically optimal when hard decisions are rare
   and identifiable; the risk is misidentification, held by the same review.
3. **The main economy is in updates, not first writes.** Fingerprint + editorial/substantive +
   evidence version identifiers make the re-review scope computable: the claim plus its
   dependants, not the whole unit. Without this, every edit means either a full re-review or
   trust erosion. The source-copy cache amortises evidence retrieval across units and across
   re-reviews; offline review removes the network cost when the cache covers the outcome. The
   fixed price is cache upkeep (ingest, versions). This is the design's most underrated
   economic mechanism.
4. **Cached input.** Method texts, the rubric and brief templates are stable across units →
   prompt caching; the design counts cached input separately — the right metric. A brief with
   locators instead of full sources keeps the author's context small; the reviewer fetches
   what it needs — cost moves to where judgment happens.
5. **Owner time is the scarcest resource**, and it is counted. The CLI validates the mechanical
   part; pedagogical judgments stay in the report; automation is limited to what the pilot
   makes visible. The claim register and batch tracker are deferred until a demonstrated
   coordination problem — a correct lean decision: they are fixed costs without proven benefit.

**Gaps:** no per-unit-type cost model (evidence cost differs strongly for a spoken answer, a
computed problem, and entry into a new field); no latency budget for networked review; batch
economies (shared evidence across units) are untested — the seven-stage proposal is kept
optional, which is fine.

### Plans: deadline

"Backwards from the deadline" reads naturally: reserve the last-week revision and the
oral-answer phase first, fit coverage into the remainder. Feasibility is computable:
`Σ effort(coverage) ≤ (weeks − reserved) × hours/week`. But the design does not say what
happens when it does not fit. Options:

| Strategy | Assessment |
|---|---|
| Cut by weight with **prerequisite closure** | Correct: a dropped unit orphans its dependants — the cut set must be closed downwards over the graph. Deterministic, honest; the plan marks "coverage incomplete: X of Y" |
| Compress per-unit time | Reject: violates the rubric, quality drops silently — against the whole philosophy |
| Warn + partial plan | Minimum viable: an explicit uncovered list and the reason |

Recommendation: a feasibility test at build time; when infeasible — cut the least-weight closed
set plus an explicit uncovered banner; never compress time silently.

Two non-obvious points:

- **Integrated budget.** During preparation, the revision ladder of already-covered units
  competes for the same hours/week with new coverage. A plan that assigns all hours to coverage
  is optimistic. The budget must be `coverage + ladder revision + oral practice` — otherwise
  the final revision week collides with overdue debt accumulated during the coverage phase.
- **Drift and recovery.** The plan is a pure function of `(tree, state, goal, date, pace)`.
  Fell behind → rebuild the plan from the current state, no sunk cost. This follows from
  "plans by code", but should be fixed explicitly as the recovery mechanism: replanning is
  deterministic and needs no LLM.

### Plans: effort

The hours/week cut needs a per-unit effort estimate. The design has "weights" (LLM-extracted,
human-reviewed) but neither a unit of measurement nor calibration:

| Approach | Pros | Cons |
|---|---|---|
| Explicit hours per unit (LLM suggests, human approves) | Honest, transparent | High upkeep, cold start |
| Weights × a declared pace factor | Cheap | Opaque mapping, drift |
| Calibration from actual times in reader history | Adaptive, deterministic (code, not LLM) | Needs data, cold start |

Important: calibrating effort from history does **not** violate "does not learn from answers" —
that ban is about the interval ladder (the system does not infer recall quality). Estimating
time from timestamps is different, safe learning. Recommendation: start with explicit hours (or
weights with a declared factor); add calibration later if the pilot shows systematic bias.

Three specification gaps:

1. **Effort includes companions.** The unit boundary puts solution/code/self-check in the same
   unit — an estimate without them systematically underestimates the plan. The self-check
   attempt time is study time too.
2. **Atomicity versus the week.** A unit is one assessable outcome, indivisible. If its effort
   exceeds the weekly budget: a multi-week unit or an explicit flag? Unspecified.
3. **Canonical tie-break.** Topological order is not unique; `--prefer-verified` is only a
   partial tie-break rule. Without a full deterministic order (e.g. verified on prerequisite
   tie → weight descending → lexicographic path), the "reproducible" claim weakens: two valid
   topological sorts give different plans. One full rule must be pinned.

### Plans: cycles

The prerequisite graph must be a DAG; LLM extraction will produce cycles (some are real mutual
dependencies, some extraction errors), and they will appear as material grows.

- **Detection is code, at every build.** SCC (Tarjan) on `verify` and at plan build, not once
  at extraction: graph drift is a normal regime, not an exception.
- **Policy per edge kind.** The design already distinguishes three link semantics: navigation
  link, study prerequisite, claim-support dependency. Cyclicity should be forbidden only for
  hard ordering prerequisites; "soft" recommendations may cycle. A natural continuation of the
  distinction already laid down.
- **Resolution is human, never silent.** Options: (a) a human fixes the graph — consistent with
  "inputs reviewed by a human"; (b) contract an SCC into a super-unit — violates one-outcome
  assessability, reject; (c) break the weakest edge by weight — dangerous, silently drops a
  real prerequisite, reject as an automatic action. Optionally — a declared "co-requisite"
  edge kind (study together, no order) that honestly absorbs mutual dependency; this is a
  design extension, an owner decision.

### Summary of spec gaps

Concrete places the design should pin down (all owner decisions; recorded as A2–A7 in
`_aitna/TASKS.md`):

1. Degradation rule for an infeasible deadline (closed cut + uncovered banner).
2. Integrated preparation budget: coverage + ladder + oral practice.
3. Effort unit and calibration; companion inclusion; over-week atomicity.
4. A canonical full topological tie-break.
5. Cycle policy per edge kind + detection at every build.
6. Explicit "the plan is a pure function; rebuild = drift recovery".

---

## Fingerprint and editorial-boundary mechanics

Same date, model and commit as the banner above. Deep dive into the status fingerprint and the
editorial/substantive boundary (initial-design §2: "Editorial and substantive changes", "Adding
information to an existing note", "Article and file boundaries"; M2 exit criteria). Analysis
only; the design doc was not edited. The method's source is abstracted to "the reference
project". The gaps below are recorded as A10–A16 in `_aitna/TASKS.md` (A8/A9 are reserved by
`docs/design/study-graph.md` §9 for its own open design tasks); hardening options are
drafts for the owner, not decisions.

### Mechanism anatomy

Three independent dimensions of trust, not to be conflated:

1. **The unit's text digest.** Covers the article plus reviewed companions (solution, code):
   "bind the digest to the covered local file paths and contents, preserving Markdown structure
   and code whitespace". Paths are included — a rename changes the fingerprint. Excluded: tool
   metadata, exploratory material, navigation targets with their own status (M2 tests exactly
   this: editing the solution reopens the unit; editing a navigation target does not).
2. **Evidence identifiers.** Versions of the external code/data/sources actually used as
   support. "A change to a known evidence input reopens the linked claim even at the same text
   digest" — a second dimension, orthogonal to the text.
3. **Digest generation.** The legacy `rev` with its quirks (a heading becoming plain text did
   not change it) is preserved bit-for-bit for parity; the new digest preserves structure, so
   the quirk goes away. Hence the caveat: "A matching legacy `rev` alone does not establish
   rendering equivalence."

Status is a pure function: `status = f(stamp_record, current_digest, evidence_ids)`. "Changed
after review" is derived, not stored — the state cannot be forged by a record, only by content.

### Coverage algebra: what makes a stamp valid

The design states the invariant almost formally: "The tool stamps the entire accepted revision
only when the review covers the full unit, or the previous acceptance plus the reviewed diff
covers it." Unfolded:

- `A` — the accepted base revision (stamped), `C` — current content, `R` — the hunks covered by
  the new report.
- A stamp is valid iff `diff(A, C) ⊆ R` **and** the classification of `R` is adequate **and**
  the evidence identifiers match.

The first condition is **computable by code**: the tool can refuse a stamp when the current
content has drifted beyond the reviewed diff. A strong mechanical guarantee — it closes drift,
but **not** misclassification: if `R` formally covers the diff but was skimmed as "a typo"
while a "not" was lost, the stamp passes. The residual risk is the quality of judgment inside
`R`, not coverage.

### The boundary as a classification problem

| Zone | Action | Who decides |
|---|---|---|
| Excluded tool metadata | Stamp retained automatically | Code (the exclusion list) |
| Editorial on reviewed content (typo, formatting) | Exact diff + bind to the new revision (restamp), evidence reused | **The editor's judgment** |
| Substantive (definition boundaries, assumptions, signs, units, worked answers, observation conditions + dependants) | Re-review of the claim and its dependants | Judgment + rubric |

The conservative default is right: "Use substantive review when the editor cannot confidently
classify a change." But **confidence is itself a judgment**: a confident-but-wrong editor
passes. The design acknowledges the crack but does not mechanically close it. Who exactly
"checks the exact diff" on the editorial path is unspecified (the editor? the reviewer?) — the
key open question of the mechanics.

### Threat model

| # | Threat | Closed by the design? | Residual |
|---|---|---|---|
| T1 | A substantive change classified as editorial | Partially (conservative default) | A confident classifier error; the dropped "not" |
| T2 | Content drifted beyond the reviewed diff | The coverage invariant is stated | Not explicit that **the tool checks** `diff(A,C) ⊆ R` and refuses |
| T3 | Evidence changed silently | Evidence IDs reopen the claim | Cache refresh cadence; an unavailable source between refreshes |
| T4 | Digest generation confusion during migration | Legacy rev parity required | A generation marker in the stamp record is unspecified |
| T5 | Scope creep/shrink (an exploratory file enters the unit, a companion is removed) | "Keep exploratory material visibly outside" | "Visibly" is not a mechanical rule; discovery rules open until the pilot |
| T6 | False rendering equivalence (the legacy quirk) | The legacy-rev caveat | New stamps preserve structure, so the quirk goes; whitespace normalisation unspecified |

### Mechanical hardening options

Options in the project's philosophy ("mechanical by code, judgment by human"), drafts for the
owner:

1. **Load-bearing token rules (code, a ratchet — no downward override), relative to the claim
   type.** A diff touching load-bearing tokens → automatically substantive; the editor may only
   escalate, never downgrade. The lexicon is **per claim type, not math/code-centric**: material
   may be purely descriptive (no program, no formula). For computed claims: numerals, units,
   signs, math spans, code blocks, tolerances. For descriptive claims: negations and quantifiers
   ("all"/"some"/"never"), proper names, dates, causal direction, definition-scope qualifiers,
   classification membership. Worked-answer/self-check sections are load-bearing in both. Cheap,
   deterministic, catches the canonical T1 case (the dropped "not") in either kind of material.
2. **Claim-anchored diff.** Key claims already carry locators (for evidence) → mapping hunks to
   claims is computable. A hunk intersecting a key-claim span → substantive. A hunk on reviewed
   content mapping to no claim → substantive by default (unknown = unsafe). This makes
   "affected claims cannot be bounded" detectable rather than declared.
3. **Classification confirmed by the independent reviewer (a cheap diff pass).** The editor
   proposes editorial, the reviewer confirms; restamp only after confirmation. Four-eyes on the
   boundary itself. Cost ≪ a full unit review; closes the T1 residual mechanically (the
   classification becomes a reviewed artifact, not the editor's word).
4. **Coverage check in `stamp` (code).** Refuse when `diff(base, current) ⊄ reviewed hunks`.
   Turns the invariant from prose into a gate. Closes T2.
5. **Evidence watch.** `status`/`verify` re-resolves evidence IDs against the cache; the refresh
   cadence is declared in the contract; source unavailability between refreshes is an
   acknowledged residual, not silence.
6. **A generation marker in the stamp record.** Legacy vs new digest; the tool knows which
   interpretation to apply. Parity preserved, T4 closed.

The combination 1+2+3+4 moves the boundary maximally into code: the irreducible semantic
judgment stays with the reviewer, but already inside a confirmed classification and a checked
coverage. All of it is **claim-type-relative**: a purely descriptive unit (no program, no
formula) has no `value`/`computed_by` layer, and its support runs through the source/quote path;
the mechanical layer must degrade to that path, never demand a generator, and coverage checks
must not count the absence of computed evidence as a defect.

### Gaps and open questions (recorded as A10–A16)

- **Whitespace normalisation (A10).** "Preserving Markdown structure and code whitespace" — code
  byte-for-byte, Markdown structure preserved. But trailing whitespace/line endings in prose?
  Without a normalisation rule — false "changed after review". Proposal: normalise prose (EOL,
  trailing), code byte-for-byte, block structure preserved; the rule documented and deterministic.
- **Pure rename/move classification (A11).** A path-bound digest → a rename changes the
  fingerprint. The design: "Review the move, links and affected meaning against the accepted
  version." Classification not given. Proposal: auto-editorial only when content is identical
  and links resolve; otherwise substantive.
- **Covered-paths manifest (A12).** Since the digest binds to paths, the stamp must record the
  manifest of covered paths — otherwise T5 is uncheckable. Discovery rules are open until the
  pilot (honestly recorded), but the manifest in the stamp record is a mandatory part of the
  mechanics.
- **Who confirms the editorial classification (A13)** — unspecified (see hardening 3).
- **Evidence refresh cadence and outage detection (A14)** — unspecified.
- **Generation marker in the stamp record (A15)** — legacy vs new digest coexistence mechanics.
- **The coverage gate explicit in `stamp` (A16)** — T2: the tool must check `diff(A,C) ⊆ R` and
  refuse, not merely state the invariant.

### M2 exit criteria mapping

The design already tests: mismatched revision, open key finding, bounded update, same-`rev`
rendering change, known evidence change, solution-only edit reopens the unit, navigation-target
edit keeps the stamp. Proposed additions (after the hardening is accepted):

- A "not"-deletion classified by the editor as editorial → rejected by the token rule / claim
  anchor (T1).
- Drift beyond the reviewed diff → `stamp` refuses (T2).
- A rename with identical content → the editorial path; a rename with link edits → resolution
  check (T5).
- A legacy stamp + the new digest → the generation marker, rev parity preserved (T4).

### Assessment

The mechanics are sound where they are mechanical: derived status, the coverage invariant,
evidence IDs as a second dimension, generation parity. The crack is the classification judgment
at the editorial boundary, and the design acknowledges it but leaves it to a human without
confirmation. Hardening 1–4 moves the boundary toward code-checkable rules in agreement with the
project's philosophy, leaving the reviewer only the irreducible semantic judgment — already
inside a confirmed classification and a checked coverage. The design's conservative default is
right, but insufficient on its own.

---

## Study-graph design review

Same date and model as the banner above. Reviews `docs/design/study-graph.md` (new, uncommitted
at review time; 418 lines, read in full) — the ontology and graph model over the corpus. The
method's source is abstracted to "the reference corpus"; its measured baseline is cited by
section, not re-described. Analysis only; the design doc was not edited. The two open design
tasks it records (§9.1/A8, §9.2/A9) were subsequently drafted in
`docs/design/declaration-forms.md` (design draft for the owner, not a decision).

### Assessment

Strong and internally consistent with the project's philosophy. It names the hole exactly: plans,
review and change-impact all assume a graph nobody produces; one object answers all three. The
five rules (derived never hand-edited; nothing model-invented is a key; every edge carries
support; a gap stays a gap; ordering power is human-only) are the initial-design principles
transferred to the graph. The measured baseline (§2) with re-runnable extraction rules, honest
coverage and label drift, hard/soft cycle policy in the schema, absent relations as decisions
(navigation ≠ order, similarity ≠ relation, no `related` catch-all), byte-stable build, the
scale argument ruling out a graph DB/server with iterative Tarjan, document-graph-first (§5),
and the honest "the graph does NOT close the editorial crack — it removes the blindness" are all
mature. Migration "useful before any file is edited" (§8) and non-goals (§10) are in place.

### Findings

**G1 · Important · Descriptive material must not be required to have a generator (owner's
correction).** §9.2 frames computed material as "the actual prize", and §7 makes `claim without
supported_by` blocking for a stamp. The model already has the universal path
`claim → supported_by → source` with a verbatim quote — correct. But it must state explicitly:
`value`/`computed_by` are **optional kinds**, absent for purely descriptive units; the "wired to a
generator" check is **N/A, not a defect** for them; coverage metrics do not penalise the absence
of computed evidence; the two-result split (stdlib wired / extras reproduces) applies only to
computed claims. Otherwise a descriptive topic can never pass the gate. The same constraint
applies to the fingerprint load-bearing lexicon (already amended in the section above).

**G2 · Important · Claim identity versus locator drift.** `claim id_from = unit + locator`. A
locator (heading/line) drifts on any edit — exactly what the fingerprint tracks. An editorial
edit changes the locator → changes the claim node id → graph churn → the blast radius (§5, stamp
scope = node set) is computed over non-existent nodes. Need a **stable claim identity** (a
declared anchor) separate from the **resolved locator** (position at build). The same addressing
problem §9.1 solves for terms/rules; claims need their own answer. Linked to A10–A16 and §9.1.

**G3 · Important · The stamp gate versus the theme's vocabulary rule.** §7: "term used, never
defined → blocking for a stamp", but §2 measures themes that keep no glossary **by rule**. An
absolute gate makes those themes never stampable. The check must be **relative to the theme's
declared vocabulary policy** (rules map): "used but never defined" is a blocking gap only where
the theme requires definitions. Otherwise the gate contradicts the rules map and G1.

**G4 · Medium · Route closure depends on the unfinished outcome identity.** §6: a route is a
closure over outcomes ("choose outcomes, take the transitive prerequisite set"). But
`outcome id_from = §9.1`, and today an outcome is a prose blockquote with no id. Until §9.1 lands,
closure over outcomes is not computable. Interim needed: closure over **units** (addressable
today), outcomes as attributes; §6 should state this rather than present the closure as ready.

**G5 · Medium · One normalisation spec for all.** The verbatim quote of `inferred` edges
("checked mechanically"), name resolution (id → title → filename), term recognition and the
digest (A10) all need text normalisation. Divergent rules make the quote check false-fail. Need
**one owner of normalisation**: language-aware exact (NFC, case, EOL/trailing for prose; code
byte-for-byte), no fuzzy merge. §9.1's "alias sets matched exactly after normalisation" is the
same infrastructure.

**G6 · Medium · The gap → node transition is unspecified.** `gap id = normalised surface text`;
two different missing things with one surface text collapse. When a gap is written, edges must
rebind to the real node **without losing mention history** and **never automatically** (rule 2).
Need a human-declared mapping `gap id → new node id`, recorded; the author plan ranks gaps, but
resolution is an owner decision.

**G7 · Low · The `computed_by` support record for reproducibility.** §9.2 "the same calculation"
= inputs, data snapshot, version, seed. For the reverse edge (generator recomputed → reopen
claims) to work, `computed_by` support must carry {artifact path, input hashes, seed, version}.
This joins the fingerprint's evidence-ID dimension (A14 evidence watch). Stdlib checks wiring,
extras checks reproduction; never merge the two results (already correct).

### What is already correct

Origin classes `author/source/inferred` with the quote check; corroboration = one edge, two
supports (mirrors the evidence rule); only `requires` acyclic; byte-stable + rejection counting +
corpus-fingerprint binding + offer-never-write; scale rules out a graph DB; §5 honestly does not
claim to close the editorial crack; §8 degrades honestly at measured coverage; §11 open decisions
with positions — the owner decides.

### Recommendation

G1–G3 are load-bearing (gates and identity) and should be closed before the first build; G4–G6
are §9.1 dependencies; G7 is §9.2 detail. The document is ready as a model; §9.1 is the gating
design (the writing surface of every article, identity of terms/rules/claims/outcomes), and §9.2
rests on claim addressing.

### Disposition

The design task (§9.1 then §9.2) was drafted in `docs/design/declaration-forms.md`: shared
infrastructure (normalisation A.1, stable anchors A.2, marker map A.3), concept declaration
(vocabulary as identity owner, alias sets, multi-domain membership, policy-relative gate,
outcome/claim addressing), and computed material (optional kinds, declared tolerance, the
reverse edge, the stdlib/extras two-result split). G1–G7 are addressed there as draft positions
and open decisions (D-ANCHOR, D-VOCAB, D-DOMAIN, D-GATE, D-TOL, …) for the owner; none is decided
by the draft. The descriptive-material constraint is a standing constraint of that document.