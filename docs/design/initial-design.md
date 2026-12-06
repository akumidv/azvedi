# azvedi — initial design

> **Superseded as current truth by [azvedi.md](azvedi.md).** Kept as research and rationale; where it disagrees with azvedi.md, azvedi.md wins.

Status: **design stage, draft for the owner's approval.** No study-engine mechanics is implemented: the repository
holds the licence, design documents, the derived files (§9) and the development preparation (§8) — an installable
empty `azvedi` skeleton and the akmon dev layer. Every capability below is labelled **exists** (works today in the reference project, see §0) or
**design-only**. Name: `azvedi` — repository, project and Python package (see §10). Licence: Apache-2.0.
Language of this document: English — the package's technical and working documents are English; the learner's
material is not (see §2.5).

## 0. Where the idea comes from

azvedi does not start from nothing. The method it ships was worked out, and runs today, inside a **reference project**
(exam preparation across several technical topics): a private repository with a large corpus of study
documents, a checker that turns a draft into a *verified* document, a reviewer that runs a second model of another
family with internet access, a source-key scheme, a reader with spaced revision. In that repository the method and the
subject matter are mixed in the same files. azvedi is the plan to separate them: the **method** becomes a package,
the **subject** stays in the project that uses it. "Exists" below always means "exists in the reference project, in
code not yet moved into this repository".

## 1. Pitch

**azvedi is a Python development dependency for building trustworthy study material and a personal learning plan.**
A learner can study at their own pace, prepare for an exam or interview, or enter a new subject area. The consuming
project owns the domains, goals, sources and learner state. Its `study.toml` and agent instructions configure the
method. azvedi supplies the article rubric, evidence and review workflow, status, checks, planner and reader.

Large language models can propose a curriculum, draft study units, suggest illustrations and independently inspect
material. Each task starts from explicit learning outcomes, scope and inspectable evidence. Earlier chat answers and
model recall can suggest what to look up. Claims enter trusted study material after their scope and support have been
checked and the accepted revision has been stamped. The workflow also supports material written by hand.

**The problem it addresses.**
- Long authoring sessions drift as decisions, conventions and source boundaries drop out of context. Model recall
  can supply a plausible but invented date, attribution, definition or formula condition. Inspectable evidence,
  explicit scope and fresh review contexts make these failures detectable.
- Generation, illustrating and verification all consume tokens and owner time. The method budgets the whole path
  to an accepted learning outcome and uses deterministic checks for work that code can decide.
- There is no durable personal track: no plan that follows the material's real state (which topics are written,
  which are verified, which the learner has already read and when to repeat them).

## 2. Core ideas

1. **The topic is described by the project; the method comes from the package.** The package contains no topic: not
   one formula or interview question. A project says *what* it studies; azvedi says *how* it is built and verified.
2. **Three reader plans plus an author plan** (design-only, §6):
   - *study* — what to read in which order, with a pace;
   - *revision* — what to repeat now, from the reader's state and an interval ladder;
   - *preparation by a date* — fits first study, goal-specific practice and revision into a shared budget;
   - *author plan* — what is still unwritten (exists today as a hand-kept plan file; rebuilding it from the tree is
     design-only).
3. **Material language is the learner's choice.** `study.toml` sets `[language].texts`; study material, plans, agent
   replies to the learner and the reader interface follow it. The package's own working documents (review prompts,
   reviewer checklist, agent and skill templates, method texts, tool documentation) are English and live only in
   the package; the project holds a generated, never hand-edited copy.
4. **Evidence matched to the claim.** A reviewer can inspect sources, check an inference or derivation, or
   reproduce a scoped observation. Where code supplies a calculation or chart, examples and published outputs use
   the same calculation. The reference project's source → code → text rules and tooling **exist**. The broader
   [learning method](learning-method.md) specifies source-grounded model work, token budgets and illustration
   across domains. These additions are **design-only**.
5. **Prepare → check → stamp** (**design-only**). Write one assessable study unit with a proportional independent
   review. Start with evidence locators in the article and outcomes in the review report. The reference project's
   seven-stage proposal remains an option for batch coordination. The pilot will test the value of a second review
   pass and whether a separate claim register earns its upkeep.
6. **Status `draft` / `verified` bound to a content fingerprint** (**exists**). Only the tool stamps `verified`
   after review and triage, storing date, engine, report and a fingerprint of the reviewed content. A fingerprint
   mismatch derives "changed after review". The proposal below checks the exact reviewed content and handles
   editorial changes and evidence changes explicitly.
7. **Independent review** (**exists**): a different model family in a clean context reaches its own verdict from
   the material and evidence. The reference runner requires networked review for stamping. The proposed workflow
   also supports offline review when locally available evidence covers the outcome.
8. **Harness neutrality** (**exists** as a rule). Any agent harness or by hand: tools are plain scripts with stdout
   and files; harness folders hold only thin generated wrappers. Rules name *kinds of work* ("economical drafting",
   "independent review"); concrete model names appear only in the consumer's contract mapping.

```mermaid
flowchart LR
    A[1 skeleton] --> B[2 sources] --> C[3 text] --> D[4 automatic checks]
    D --> E[5 cross-check] --> F[6 external review] --> G[7 triage + stamp: verified]
    D -.defect.-> C
    D -.key unresolved.-> B
    E -.source wrong.-> B
    E -.text distorts.-> C
    G -.edit touches a load-bearing claim.-> D
```

The diagram records the reference proposal for coordinating separate writing and review stages. The section below
describes the proposed default for azvedi.

### Workflow revision checkpoint (proposal)

**Resume here.** An offline replay on three reference notes informed this proposal for interviews, exams, and entry
into a new field. The proposed defaults are an economical author, a compact article, and one independent review.
Start with the article criteria and file boundaries, then run the two controlled experiments in M0. These choices
and their migration remain proposals for the owner.

#### Prepare, check, stamp

1. **Prepare.** Define the learning outcome and evidence in a short brief. Draft one study unit by hand or with an
   economical author. Give each key claim a locator or a reproducible check. A claim is key if changing it would
   change what the learner should understand, answer, calculate, or do. Use the note and a short review report to
   trace claims. Revisit a separate register if the pilot exposes repeated gaps across notes.
2. **Check.** Run the available mechanical checks for links, source keys, and reproducible examples. In one
   independent pass, the reviewer checks the actual supporting material, definitions and their boundaries, formula
   assumptions, the scope of practical observations, and a representative worked answer. A rerun establishes
   reproducibility. An independent calculation, derivation, or reference case checks correctness.
3. **Stamp.** Resolve substantial findings against the learning objective. The tool binds the stamp to the exact
   revision accepted in the review report. A key claim changed during triage goes through review again, together
   with the examples and conclusions it affects.

#### What a study article must deliver

A **study unit** gives the learner one observable outcome and can be scheduled, reviewed, and marked for revision
as a whole. Its **article** is the entry page. The reader should be able to perform the stated task after reading the
article with its declared prerequisites.

| Required material | Acceptance criterion |
| --- | --- |
| Outcome and prerequisites | State what the learner will explain, calculate, diagnose, or decide and name any prerequisite the explanation relies on. A reviewer can tell whether the task was completed. |
| Explanation and limits | Define the terms needed for the task, explain the reasoning, and keep the assumptions and limits next to the rule. Preserve any condition, sign, unit, or convention that changes the result. |
| Representative example | Show the input or situation, the reasoning, and the result. Say whether a practical example is synthetic, measured, historical, or a heuristic where that distinction affects the takeaway. Include one boundary or counterexample when it prevents a likely wrong conclusion. |
| Self-check and expected answer | Ask the learner to apply the idea to a changed input or a nearby case. Give an answer with enough reasoning to diagnose a mistake. The answer may be a separate linked file when seeing it would spoil the attempt. |
| Evidence for key claims | Link to the support close to the claim. For computed results give inputs and a short derivation or a reproduction command. The reviewer can distinguish reproducibility from independent confirmation. |

Use the same rubric across goals. For an interview, ask for a spoken explanation and a follow-up that changes an
assumption. For an exam, use the target answer format, such as a timed worked problem or a short argument grounded
in evidence. For entry into a field, ask the learner to distinguish cases and justify a next action. For personal
study, use a task that demonstrates the learner's chosen outcome. A diagram, timeline, annotated excerpt, chart,
worked example or other illustration earns its place when it helps the learner do that task. See the
[illustration criteria](learning-method.md).

The reviewer attempts the self-check before reading the supplied answer, compares the result with the article, and
checks the key claims against their support. A missing, unsolvable, or misleading self-check, a material error, or
an unsupported claim required for the outcome blocks the stamp. The stamp covers the reviewed material and its
stated outcome. The learner records their own study progress separately.

#### Article and file boundaries

Start with one article in the unit's `README.md` under the configured unit root. Keep the explanation, decisive
conditions, and a minimal example together. Use the following decision rules when the material grows.

| Situation | Layout |
| --- | --- |
| The content helps answer the same self-check and belongs on the main reading path | Keep it in the article. Use headings and anchors to improve navigation. |
| The content supports the same task but is large, runnable, optional to read, or reveals an answer | Link to an appendix, solution, code, data locator, or chart from the article. A companion presented as reviewed material belongs to the unit. |
| The learner can demonstrate a separate outcome, with its own self-check, and there is a reason to study or repeat it independently | Create a separate unit with its own article and status. Link any prerequisite and keep each explanation and self-check usable in its stated scope. |
| The page groups units or provides a revision summary | Keep it as a section index or summary. Follow the relevant unit for the full explanation. A summary that repeats a key claim keeps its decisive conditions. Indexes and summaries do not create extra repetitions by default. |

Length is a reason to check readability. Separate learning outcomes and revision needs determine the unit boundary.
For example, a long derivation of a metric and its worked example can share one unit. Designing a test to decide
whether an observed metric change exceeds noise may deserve another unit with its own problem. The same rule applies
to a short addition that introduces an independently useful decision. An index, a linked solution, and source
citations belong with the unit or section they support.

```text
notes/<section>/README.md                 # section navigation
notes/<section>/<unit>/README.md          # article and self-check
notes/<section>/<unit>/solution.md        # answer to the self-check, same unit
notes/<section>/<unit>/example.py         # executable companion, same unit
notes/<section>/<next-unit>/README.md     # independently assessed outcome
```

The article is the canonical entry for one status, plan item, and reader history. Include the article and reviewed
text or code companions in the unit digest. Keep exploratory material visibly outside that scope. For external code,
data, or sources, identify the inputs the result actually uses. Check displayed charts against their generator and
inputs when they carry a key conclusion. A prerequisite informs the study plan. A cross-unit dependency that
supports a specific claim also informs review of that claim. Ordinary links are navigation.

Apply the layout rules to new or intentionally reorganized material. Migration captures existing entry paths,
fingerprints and reader state before any reorganization. A move within a reviewed unit can change its fingerprint.
Review the move, links and affected meaning against the accepted version. When splitting a unit, assess the two
outcomes independently. Keep existing links working where practical and transfer study history only where the
same outcome survives. A split does not confer verification on either changed unit by itself.

#### Economical drafting

Give the author one task with the learning outcome, audience, required conditions, relevant evidence excerpts or
locators, and any command for checking the example. Use the article rubric as a short shared template. Provide the
sections and inputs needed for this task. An author can draft the outline in the same pass, mark gaps, and apply
bounded fixes. For updates, supply the diff and affected passages with their existing support.

Use scripts for deterministic work such as regenerating output, checking links, and preparing a diff. Ask a more
capable author or specialist for a named hard decision, such as a disputed definition, an unresolved derivation, or
an unexplained mismatch between the text and a program. The independent reviewer can inspect supporting material
directly and chooses the effort needed for the claim. A more expensive author does not change the acceptance rubric.

The pilot compares economical drafting with a more capable author using the same brief. A separate strong-model
outline or a second review may be worth its cost on hard tasks or a coordinated batch. Revisit these options if
economical drafting repeatedly loses conditions, review turns into rewriting, or the measured total cost rises.

#### Editorial and substantive changes

- **Editorial.** A change limited to excluded tool metadata retains the stamp. For an obvious typo or a formatting
  change to the reviewed content, check the exact diff and bind the result to the new revision. Reuse the evidence
  for unchanged claims. A matching legacy `rev` alone does not establish rendering equivalence.
- **Substantive.** Recheck a change to a definition boundary, assumption, sign, unit, worked answer, or conditions
  of an observation, plus its dependants. A change to the supporting edition, data, or code can require this path
  even when the Markdown stays identical. Use substantive review when the editor cannot confidently classify a
  change. Review the whole unit when the affected claims cannot be bounded.

#### Evidence when the original is unavailable

Match the evidence to the claim. A definition needs support for its essential features and scope. A formula or
method needs support for its result and assumptions. A practical observation needs the conditions under which it
was made. A worked answer can be checked by an independent calculation or a short derivation.

1. Use an identifiable local or archive copy of the relevant version, or an excerpt that retains the necessary
   context. Record the version and the actual locator the reviewer used.
2. Look for an accessible source that supports the precise claim. A derivation from checked premises or a
   reproducible observation under stated conditions can also support a claim within that scope.
3. For a stable explanation or bounded account of practice, use several weaker sources when independently prepared
   accounts agree on both the idea and the conditions being taught. Multiple copies or retellings of the same
   underlying evidence count as one line of support. A precise formula, numeric result, or guarantee requires
   evidence that lets the reviewer check that result. Where important definitions or conditions differ, identify
   the applicable convention or teach the variants with their contexts.
4. Narrow or drop unsupported wording. Keep an optional open question visibly outside the material used for
   preparation or revision. Keep the unit in draft if an unresolved claim is required for the learning objective.

An outage can be resolved with an identifiable copy of the reviewed version. A known change to the supporting
content calls for checking the affected claim. The independent reviewer needs access to the evidence used for
the verdict and can work offline when those materials are available locally.

#### What the offline replay changed

The replay used one existing note each from three different themes in the reference repository at `01e8355`.
All three were written and still held draft status. We ran their existing example programs, independently checked
representative calculations, and simulated one addition per note in memory. Each addition changed its `rev`.
The replay covered an overbroad definition, a gross-versus-net conclusion that disagreed with a running example,
and a missing formula condition in a short interview answer. A change to the setup of a synthetic example,
a new boundary case in a local model, and a worked example with an explicit discount each had a bounded scope.
We did not reopen external evidence, change the notes, or stamp them. These results exercise the workflow and its
review scopes. They do not measure review cost or comparative defect detection.

The reference design split the work to route mechanical tasks to scripts or cheaper models, surface missing
assumptions before drafting, and make work visible across a batch of notes. It also had two independent reading
steps. The pilot can test their incremental value. For ordinary work in azvedi, keep skeletons and evidence
preparation within authoring, pack mechanical results and evidence locators into one independent review, and
resolve findings before stamping. Add a specialist or second reviewer for a specific unresolved question. Keep
batch tracking and a separate claim register optional until they solve a demonstrated coordination problem.

#### Adding information to an existing note

1. Choose the base. A draft gets its first review against the full learning objective. For a reviewed note, compare
   with the last accepted revision and its evidence. Review the whole unit if that base is unavailable or the impact
   cannot be bounded.
2. Identify what the addition changes for the learner. Review a new claim or worked example together with the
   affected definitions, assumptions, code or data, interview answer, exercises, and summaries. A previously
   reviewed premise can support a new derivation. A new claim about a library, venue, or population needs evidence
   matching its version and scope. If it cannot be supported, narrow it to a derivation or explicitly scoped
   example where valid, move an optional question out of the reviewed material, or leave a key finding open.
3. Record the base revision for diff review, the reviewed revision, what was checked and where, and what remains
   open. Use a focused independent recheck after a substantive fix. The tool stamps the entire accepted revision
   only when the review covers the full unit, or the previous acceptance plus the reviewed diff covers it.

The legacy fingerprint also stayed unchanged when a Markdown heading became plain text. Preserve legacy `rev`
values and their existing interpretations for migration. For new reports and stamps, bind the digest to the covered
local file paths and contents, preserving Markdown structure and code whitespace. Record identifiers for the external
code, data, or source versions actually used as evidence. `stamp` matches the report to the current digest and
evidence identifiers. A change to a known evidence input reopens the linked claim even at the same text digest.

#### Implementation sequence

**M0 baseline and manual pilot.** Pin the reference revision and configuration. Capture status and `rev` across the
tree, representative review prompts and progress tables, source and chart checks, and the reference test results.
Record entry paths and representative reader history before any intentional layout change. Run two experiments with
the article rubric above and record the results in the consuming project.

1. **Compare authors.** Use three short briefs, one each for an interview answer, an exam problem, and a task for a
   learner entering a field. Give the economical and more capable authors identical scope, evidence, and checks.
   Review their work in independent contexts without the author identity. Predefine the expected answers and the
   important conditions, such as a definition boundary, the basis for a reported result, or a formula assumption.
   Include a bounded addition and a case where a side topic could be either a companion or its own unit. Check that
   the learner can still reach and solve the exercise without losing an essential condition to another file.
2. **Compare review passes.** Use the same frozen drafts, evidence, and rubric for one and two independent review
   passes. Include a prose typo, a rendering change at the same legacy `rev`, a missing key assumption, a new
   worked example, an identifiable source copy, independent secondary support, and insufficient or contradictory
   support. Compare missed key defects, time through acceptance, and scope of rework.

Include a source-based, non-computational unit and a case that benefits from an illustration. Give each paired
comparison the same outcome and acceptance rubric. Record input, cached input and output tokens by role, available
cost for all attempts, review and rework time, and owner time, including illustration and its verification. Count
blocked and rejected attempts alongside accepted units. Compare effort per accepted unit alongside missed key
defects, source coverage and whether the learner can complete the self-check. Review paired cases individually
before choosing defaults. The cases provide evidence about the tested workflows.

| Milestone | Deliverable and exit criterion |
| --- | --- |
| M0 · Baseline and pilot | Save baseline and manual pilot results separately. Record the chosen article, layout, and drafting defaults for owner review before making them package requirements. |
| M1 · Contract as data | Read `study.toml` with reference defaults and compare its outputs with M0. Draft plain-text brief, article, and review templates from the pilot. Map models in the consumer contract. |
| M2 · Core and offline workflow | Port `status`, review, sources, and checks with legacy entry points preserved by shims. Compare legacy `rev`, statuses and command outputs with M0. On one new unit, run `check` → saved independent report → `stamp` → `status` offline. Exercise mismatched revision, an open key finding, a bounded update, same-`rev` rendering changes, and known evidence changes. Check that editing only the solution reopens its unit and that editing a navigation target with its own status leaves that unit's stamp valid. |
| M3 · Charts and reader | Move the extras and run their parity checks. Show the article and companions under one reader entry and an independent unit under its own entry. Check existing paths, states, and revision history. |
| Graph pilot · before plan integration | Build a read-only projection from existing declarations in one real role route. Compare objectives, conditional dependencies, gaps, and weakly known portions with the hand-written route. Preserve article paths, history and legacy `rev`. Add review bindings and term or value declarations only on units that need them. |
| M4 · Harness wrappers | Generate thin wrappers from the method and templates. Compare their behavior with existing entry points. Add authoring automation only where the pilot shows enough savings to justify it. |
| M5 · Method imports | Separate the shared method from topic rules, verify rule links and topic overrides, and keep existing material readable at the same paths. |
| M6 · Version pin | Verify a clean install from the built wheel in an unrelated synthetic consumer. Exercise authoring, review of an update, and separate units and companions. Exercise deterministic plans against the study and revision contracts before pinning a release. |
| M7 · Shim removal | Remove old entry points after usage and parity checks, with links and tests green. |

The first working slice is one study unit written, verified, and updated with effort proportionate to the change.
Keep pedagogical judgments in the report. Let the CLI validate mechanical results, evidence handles where available,
and the match between the report and the reviewed content. The final report schema, any configurable file discovery
rules, and the need for a separate register or stage tracker remain open until the pilot. Keep automation limited to
the parts of the workflow whose failure modes and costs the pilot makes visible.

## 3. How a project attaches it

azvedi borrows only the **attachment model** from akmon (§7): carrier, mount modes, a record file, `init` / `sync` /
`verify` / `update`, a core without dependencies. The study logic is azvedi's own. All of this is design-only.

- **Carrier and pin.** A Python wheel; the project lists it in a *development* dependency group, pinned by git tag:
  `azvedi @ git+<repository>@vX.Y.Z`. Until the repository has releases, a local `path` dependency is allowed.
- **Commands** (one console program, `azvedi`):

  | Verb | What it does |
  |---|---|
  | `init` | creates `study.toml`, a tree skeleton, the method connection |
  | `sync [--check]` | materialises the method texts and harness wrappers; never touches hand-written text; `--check` reports drift (for CI) |
  | `verify` | reports: contract valid, record consistent, no drift; writes nothing |
  | `update [--ref vX.Y.Z]` | moves the pin, prints `Breaking`/`migration` lines from the changelog, then syncs; never commits |
  | `status` · `review` · `stamp` · `restamp` · `ingest` · `migrate` | review and status tooling (**exists** as one script) |
  | `check` · `sources` · `charts` · `reader` | links, terms, rule anchors, source keys; charts; the reader (**exist** in parts) |
  | `plan` | the study, revision, preparation and author plans (design-only) |

- **Mount modes.** v1 proposes `package` (permanent, git tag), `path` (local, during migration), `vendored` (a copy,
  offline). `submodule` / `subtree` wait for a consumer (open decision D-MODES).
- **Record file.** `.azvedi.toml`, written only by the tool: version, mount mode, last sync, the materialised files
  with hashes. It is separate from `study.toml`, which a human writes (D-RECORD).
- **What `sync` materialises.** A folder `_azvedi/method/` with the English method texts and a managed block in
  `AGENTS.md` between `<!-- azvedi:imports -->` and `<!-- /azvedi:imports -->` that imports it (a committed import
  cannot point into a versioned virtual-environment path); generated harness wrappers. Hand-written text outside
  the block is preserved. Whether to commit the generated copy is open (D-METHOD-DELIVERY).
- **Stdlib core, optional extras.** The core (`contract`, `status`, `review`, `sources`, `plan`, `checks`) imports
  only the standard library, so `check`, `status`, `verify` and `sync` run in CI and pre-commit before any extras
  are installed. Extras: `azvedi[charts]` (plotly, numpy, kaleido), `azvedi[reader]` (a small web stack for the
  reader). The engine core needs no more than `tomllib` (Python 3.11), but the project manifest states one floor for
  package and dev tools together, and the akmon dev pin (v0.4.0) needs 3.12 — so the project floor is **3.12**; the
  3.11 engine floor can return only if the dev dependency ever moves to its own environment.
- **State stays in the project.** Review reports, an optional claim register, the source-copy cache, working briefs
  and logs, and the reader's state file. The package holds no state of its own.

```text
pyproject.toml, dev group:  azvedi @ git+<repository>@v0.3.0      <- version pin (mode package)
azvedi init --mode package  -> .azvedi.toml, study.toml (skeleton), _azvedi/method/, block in AGENTS.md
azvedi sync [--check]       -> aligns what was materialised to the pinned version
azvedi verify               -> reports; changes no file
azvedi update --ref v0.4.0  -> moves the pin, prints Breaking/migration, then sync; the owner commits
```

### Minimal `study.toml` (a different topic)

A learner studies one subject, no deadline, material in English. Everything else takes the package defaults
(status words `draft` / `verified`, English). The source design abbreviates this on one line; it is expanded here.

```toml
schema = 1

[goal]
kind = "learn"              # learn | revise | interview; no deadline here

[audience]
profile = "unsystematic"    # experience exists, theory has gaps (the one profile in v1; D-PROFILES)

[language]
texts = "en"                # the learner's language: material, plans, chat, reader interface

[layout]
unit_root = "notes"         # notes/<section>/<subtopic>/README.md

[rules]
agents = "AGENTS.md"        # own topic: an empty map = one "theme" for the whole repository
```

The full contract of the reference project also sets: deadline and hours per week, layout details, status words,
evidence kinds and authority classes, source schemes and corpora, review engines and where reports go, a
model-by-kind-of-work table, and the reader's interval ladder. A project states a fact in one place: the list of
themes lives only in the rules map, not in `study.toml`.

## 4. What stays in the project, what the package provides

| Area | Package (azvedi) | Project |
|---|---|---|
| Method texts and templates | English article rubric, author brief, evidence and review method, versioned and materialised by `sync` | the managed import block and topic-specific requirements |
| Subject matter: domains, texts, exercises, illustrations, formulas and data | none | all of it |
| Contract | parser, validation, defaults | `study.toml`, the rules map and per-theme rules |
| Status and stamp | fingerprint, `status`, `review`, `stamp`, `restamp`, progress-table generation | the reports it produces, the material itself |
| Sources | key grammar, cache and copy naming, checks, resolver | the manifest, the registry of private corpora, the copy cache |
| Checks | links, term format, rule anchors, source keys, statuses | which scopes they run on (lists), exceptions |
| Illustrations and charts | pedagogical and review criteria, optional tooling for chart pages, sliders, exports and previews | illustrations, provenance, generators, inputs and publication choices |
| Reader and revision ladder | reader program, route parser, ladder logic | the reader's state file, the route list |
| Plans | the algorithms and output format | goal, deadline, pace; the tree they are built from |
| Harness wrappers (agents, skills) | templates; `sync` generates them from the model-mapping table | hand-written, topic-specific skills |
| Market data, topic code | none (not moved: a loader adapted from a GPL project, licence reasons) | all of it |

## 5. Status and open decisions

**Status: design stage. Nothing is implemented in this repository.** What exists is the reference project's code and
rules; moving it is a staged migration with a parity baseline (the fingerprint of every stamped document must not
change, otherwise all verified material would become "changed after review"). The claim register and the stage
pipeline wait for the owner's decision on a pilot in the reference project — the package must not freeze a process
that is still changing. Development preparation landed 2026-12-05 (§8): the `azvedi` 0.0.0 skeleton with one smoke
test, the akmon dev layer, CI running `akmon sync --check` and `akmon verify --strict`. The M0 baseline of the
reference project is not taken; no migration step has started.

Current leanings are recorded in §2. The owner will decide the article rubric, file boundaries, and economical
authoring defaults after the manual pilot. Revisit a more prescriptive article template if the short template
repeatedly misses learning requirements. Revisit stricter layout rules if consumers cannot identify review scope
or preserve reader entry paths with the proposed conventions.

Other open decisions (recommendations live in the source design):
D-RULES-LANG, D-REPO-LICENCE, D-EXTRAS, D-CORE-STDLIB, D-MODES, D-RECORD, D-METHOD-DELIVERY, D-PILOT-ORDER,
D-MIGRATION-ORDER, D-PROFILES, D-PLAN-STATE. Note on D-REPO-LICENCE: the source design leaned to a private repository;
this repository is public under Apache-2.0, which settles the repository, not the reference project's data.

## 6. Plans (design-only)

Inputs are the current prerequisite projection, learner-selected outcomes and route conditions, material status,
practice and revision state, effort estimates, an explicit planning date, weekly hours and an optional deadline.
An exam can supply objectives and their priority from a syllabus. An interview can use a role and a representative
task. Field entry and personal study can start from a target skill and a list of topics the learner already knows.
Output is an explanation of what to do, when and why, in Markdown and reader JSON.

- **Study.** Compute the closure of active hard prerequisites and order it topologically with a stable
  tie-break. A missing declaration is unknown. An unresolved hard prerequisite or hard cycle blocks the affected
  branch. Include drafts with their status by default and offer an explicit verified-only policy. Keep the
  preference for verified units, when enabled, within the set already eligible by prerequisites.
  Role-specific dependencies apply only under explicit learner-selected conditions. Role preferences can differ
  and break ties inside a route. Use a stable unit ID as the final tie-break.
- **Revision.** Use the existing interval ladder and explicit learner outcomes such as completed, needs repeat
  and not attempted. Record which self-check or practice task was attempted when that matters to the goal.
- **Preparation by date.** Budget first study (including companions and self-check), existing revision and
  goal-specific practice against the same hours. Use spoken answers, timed problems or case tasks according to
  the goal. Use declared effort estimates and identify unknown estimates. If the full plan cannot fit, return a
  prerequisite-closed partial plan with uncovered outcomes and reasons, including missing material or insufficient
  hours. Report unknown prerequisite coverage or effort as uncertainty. Rebuild from current progress and the
  remaining budget when the learner falls behind. A first scheduler can consider outcomes in declared priority
  order, adding each outcome with its remaining prerequisite closure and associated practice if the combined
  schedule fits. Shared prerequisites are counted once. This proposes a reproducible subset by stated priority.
- **Author plan.** Show the missing or unverified units that block selected outcomes, with the dependants they
  unblock. Keep learner study time and authoring effort distinct.

Plans are produced by **code only** (reproducible, tested); an LLM helps with the *inputs* (a skeleton for a new
topic, prerequisites and weights extracted once and reviewed by a human) and never chooses the order or the dates.

## 7. Skills the package ships

Notation and layout follow akmon's design for the skills a package ships: a skill is a directory
`skills/<name>/SKILL.md` with frontmatter `name`, `description`, `metadata.owner` (the owning repository, never a
person); it holds only what a consumer's agent needs (choices, traps, how to read a result), cites only what ships
with the package, and is self-sufficient because the package carries no `docs/`. The skill is named by topic inside
the package; the consumer sees it as `<prefix>-<name>`, the prefix taken from the distribution name (so, `azvedi-…`).
A skill is changed in the commit that changes the code it describes. Which skills are built follows the
reference project's pilot: the source design prefers one thin wrapper per harness pointing at stage texts over a skill
per stage; the list below is the *candidate* set.

| Skill (topic name) | What it covers | State |
|---|---|---|
| `author` | write or update one study unit from the brief, article rubric, and file-boundary rules | design-only (the reference project has one topic-specific authoring skill) |
| `verify` | run the relevant checks and record the evidence, its scope, and unresolved gaps for review | design-only |
| `review` | run independent review, triage findings, and stamp the accepted revision | exists in the reference project as a wrapper over the review tool |
| `plan` | build a study / revision / preparation / author plan from the tree and the reader's state | design-only |
| `draft` | capture an idea met in the wild into a holding pen with a "where could it go" table, without writing a subtopic | exists in the reference project |

**How a project gets them.** The package carries `templates/skills/*/SKILL.md`; `azvedi sync` generates the harness
folders (`.claude/`, `.qwen/`) from them by the model-mapping table of the contract, marks generated files, and leaves
hand-written skills untouched. A skill is shipped through the build configuration, not by a copy step. (design-only;
that `sync` applies the prefix is adopted from akmon's convention as a proposal, not yet a decision of this design.)

## 8. Developing azvedi itself

azvedi is developed with **akmon** (public, `akumidv/ai_akmon`), an agent-tooling standard: roles, rules, guardrails,
review. akmon is attached to azvedi as a development dependency the same way akmon attaches to any project: pinned in
a dev group (`"akmon @ git+https://github.com/akumidv/ai_akmon@vX.Y.Z"` until akmon publishes to PyPI), then
`akmon init --mode package` writes the record, the akmon block in azvedi's `AGENTS.md` and its dev layer, and
`akmon sync --check` / `akmon verify --strict` run in CI. akmon's document layout applies: decisions in `docs/adr/`,
living designs in `docs/design/` (this file), process and evidence in the dev layer.

**Done 2026-12-05:** attached at akmon v0.4.0 — `akmon init --mode package --archetype package --language python`.
The dev pin is a git install from the public repository,
`akmon @ git+https://github.com/akumidv/ai_akmon@v0.4.0` (until akmon publishes to PyPI); the tag resolves to commit
`111f850`, the same commit the owner's local checkout carried, so the akmon version is unchanged and a clean runner
installs what this project was attached at — no dependency on one machine's layout. Consequence recorded where it
bites (§3): the shared manifest gives one `requires-python` to package and dev tools, akmon needs 3.12, so the project
floor is 3.12. `[test].runner = "uv run pytest"` is pinned in `_aitna/.akmon.toml`; `akmon verify --strict` passes
(71 OK, no WARN — the one WARN this line carried, Codex hook re-approval via `/hooks`, is now green).

**Boundary.** Only akmon's *model* is used to develop azvedi. azvedi's own logic — the study method it ships — is not
akmon's and is not overlaid with akmon's roles or rules; a consumer of azvedi does not get akmon through azvedi.
(This is how the source design treats it too: akmon supplies the attachment model, nothing of the engine.)

## 9. Derived documents

The [learning method](learning-method.md) develops the domain-neutral authoring and review workflow.
The [study graph](study-graph.md), [declaration forms](declaration-forms.md) and
[graph pipeline](graph-pipeline.md) develop the derived structure and its consumers.
The [December 7 design review](../review/2026-12-06-design-review.md) records the assessment that prompted
this revision.

This design is the source of two files, both written 2026-12-05; each keeps living under its own rules and is updated
with the design, not instead of it:

- **`AGENTS.md`** (for developers and agents working on azvedi; delivered through akmon): the project goal (§1–2), the
  boundary of what is and is not in the package (§4), the package layout and stdlib-core rule, the migration
  principle "parity before removal", the language principle (English working docs, learner's language for
  material), the harness-neutrality rule, the pointer to akmon for development process (§8).
- **`README.md`** (for users attaching azvedi): the pitch (§1), the three plans in plain words (§2, §6), the
  attachment steps and commands (§3), the minimal `study.toml`, the table of what the project keeps (§4), the status
  honestly stated (§5), the skill list (§7).

## 10. Name

**azvedi** is the one name: repository, project and Python package. The split this design first carried — a repository
name of its own plus `azvedi` as the working package name — was dropped when the repository was renamed to the package
name. The word is the first letters of the Russian alphabet, "аз, веди" ("I know"). Availability of the name on the
package index was not verified by this design.
