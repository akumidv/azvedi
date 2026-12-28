# ADR 0007 — Scope and review independence

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §7, §17. Blocks are accepted commitments; open questions stay in the design.

Coverage decides everything downstream: a topic nobody planned is invisible later, because no check fails on it. And
the stamp is only as good as the independence of the review behind it. The owner directed two choices: scope is a
separate strong-model task with a package-owned task statement, and a review falls back to the author's model family
in a clean context when no other family is available. D01 and D02 record that directive and carry no decision code of
their own; D03 (D-OUTLINE-ACCEPT) and D04 (D-OUTLINE-DUAL) record the owner's later decisions on how an outline is
accepted and how many passes write it.

<a id="d01"></a>
### D01 — Scope is a verifier-level separate task with a package-owned preamble

Decision-ID: DEC-0007/D01 · Code: (owner directive)

- **Scope:** the theme outline and the unit skeleton (§17) — who writes them, from what input, and how their coverage
  is checked.
- **Premises:** the author fills the skeleton, the reviewer checks against it, and the author plan counts its gaps
  (§17); a mid-level author deciding coverage while drafting leaves its gaps invisible (Grounds).
- **Choice:** the outline and the skeleton are written at `verifier` level as separate tasks, each in a clean context
  launched by the orchestrator. `azvedi pack outline|skeleton` assembles the package preamble
  (`method/briefs/outline.md`, `skeleton.md`, versioned with the method), the goal and learner profile, a corpus brief,
  the coverage material and the theme's additive notes — nothing from the orchestrator's context. Model memory is a
  legitimate basis for scope, never evidence; every item records its `basis`. Coverage sources reach the pass as
  tool-verified TOC cards. The tool's coverage check reports gaps, memory-only items and disagreements between passes.
  Downstream: accepted items without a unit become `gap` nodes, outline prerequisites become `model-proposed`
  `requires` edges, and a missing item the outcome needs is a reviewer coverage finding.
- **Alternatives rejected:** scope as a by-product of drafting — a mid-level author decides coverage, so its gaps stay
  invisible; scope from memory alone — completeness cannot be checked; scope from one source's table of contents — it
  inherits that source's omissions (Grounds).
- **Consequences:** the method ships the two preambles; `sources/` verifies TOC cards like quote cards; `coverage`
  joins the tools; the graph and plans read accepted outline items — acceptance is [D03](#d03), the number of passes
  [D04](#d04). Coverage mapping is basis-first: a TOC entry is covered when an item's `basis` cites its source and
  locator; similarity proposals (after M0, [0004 D05](0004-migration.md#d05)) only for entries no item cites,
  confirmed by the verifier. The coverage-source inventory is frozen per run, every TOC-card entry with a stable entry
  id; sections the worker could not access are listed as `unchecked`. "None found" for a memory-only item is
  non-exhaustive; such an item stays only with the owner's acknowledgement in the acceptance record. Coverage is a chain
  of checked links (source entry → outline item → skeleton claim → article claim → evidence), each checked without a
  graph: the outline → unit map comes mechanically from the outline item id in each skeleton, the coverage report's
  delivery section lists unbuilt items, items whose units are drafts or await review and items with reviewer-confirmed
  coverage, and a mapping made under another outline digest is reported stale even when the unit files are unchanged.
- **Reconsider if:** the M0 pilot shows outline passes surface no coverage gaps that drafting and review would have
  missed.
- **Links:** design §16, §17; spec [R26, R27, R28](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — Review independence: cross-family first, same-family in a clean context as the fallback

Decision-ID: DEC-0007/D02 · Code: (owner directive)

- **Scope:** how the review driver chooses the reviewing engine (§7) and what a stamp records about it.
- **Premises:** a consumer may declare verifier-level engines of one family only; a same-family engine inside the
  author's context shares the author's transcript and is not independent (Grounds).
- **Choice:** the driver chooses in the order of independence: `cross-family` first; `same-family-clean` only when the
  contract declares no verifier-level engine of another family — a fresh process or session with no author
  transcript, memory, scratch area or prior report, the tool-built review copy and pack as the only input
  ([0001 D05](0001-trust-loop.md#d05)), and the adversarial variant of the checklist. The run record carries
  `independence`, the author engine and family (`assumed` when taken from the contract rather than the authoring spend
  record), the reviewer engine and family, and contamination `no|yes|unknown`. The rules fail closed: `yes` refuses any
  stamp; `unknown` refuses a `same-family-clean` stamp and is recorded for `cross-family`. A `same-family-clean` stamp
  is a full stamp; `status --independence` lists such units, and an `upgrade` review
  ([0001 D06](0001-trust-loop.md#d06)) reviews them later by a higher-independence engine. The M0 pilot compares the
  yield of the two kinds where both are possible.
- **Alternatives rejected:** no stamp without a second family — blocks a single-vendor consumer; same-family review
  inside the author's context — not independent (Grounds).
- **Consequences:** amends [DEC-0006/D01](0006-token-economy.md#d01)'s sentence that the reviewer is of a different
  family; the stamp record gains `independence` and the engine families; the driver refuses a run whose engine log
  shows the author's session or transcript.
- **Reconsider if:** the M0 pilot shows `same-family-clean` reviews missing defects that cross-family reviews catch at
  a rate the adversarial checklist does not offset.
- **Links:** design §7, §16; spec [R12](../specs/azvedi.spec.md).

<a id="d03"></a>
### D03 — The owner accepts a theme outline after the coverage report

Decision-ID: DEC-0007/D03 · Code: D-OUTLINE-ACCEPT

- **Scope:** who accepts a theme outline, what the acceptance covers, and what happens before acceptance and after the
  outline changes.
- **Premises:** accepted outline items become `gap` nodes and drive the author plan (D01); the outline is model-written
  at verifier level, so accepting it is the step where a model's scope becomes the theme's scope (§17).
- **Choice:** (a) the owner accepts a theme outline after reading the coverage report: `azvedi coverage <theme>
  --accept` writes a tool-written acceptance record next to the outline (outline digest, coverage-report digest).
  Until accepted, outline items are proposals: they are not gap nodes, and the author plan lists them separately.
  Accepting the outline accepts its items, not its prerequisite edges; edges are acknowledged separately
  (`--ack-edges all|<ids>`) and otherwise stay `model-proposed`
  ([0003 D04](0003-graph-similarity-plans.md#d04)). `--ack-edges all` and `--ack-memory all` are expanded at
  acceptance: the record lists every acknowledged item and edge by id, so the acknowledgement is reviewable line by
  line. The §9 guardrail "never in a bulk pass" applies to model-written declarations, not to a human acknowledgement
  of a list.
- **Alternatives rejected:** (b) the orchestrator accepts and the owner only sees the report — a model would accept
  its own scope, the failure §17 exists to prevent.
- **Consequences:** a changed outline digest voids the acceptance; skeletons cut from another outline digest are
  flagged `outline-changed` by `check` (informational); memory-only items the owner keeps are acknowledged in the
  acceptance record (D01).
- **Reconsider if:** acceptance becomes a routine click-through — outlines accepted with unread coverage gaps that
  review later finds.
- **Links:** design §11, §17; spec [R28](../specs/azvedi.spec.md).

<a id="d04"></a>
### D04 — Two independent passes for a theme outline, one for a unit skeleton

Decision-ID: DEC-0007/D04 · Code: D-OUTLINE-DUAL

- **Scope:** how many independent verifier-level passes write a theme outline and a unit skeleton, and how two
  outline passes are merged.
- **Premises:** one model's blind spots are invisible to that model (§17); a theme outline is written once per theme,
  while skeletons are numerous and already bounded by the accepted outline (D03).
- **Choice:** (a) two independent passes for a theme outline, one for a unit skeleton. The merge key is shared `basis`
  entries (both items cite the same TOC-card entry), then similarity proposals confirmed by the verifier; ids are
  assigned after the merge; unmatched items are listed as disagreements.
- **Alternatives rejected:** (b) one pass always — one model's blind spots become the theme's; (c) two passes for
  skeletons too — skeletons are numerous and already bounded by the accepted outline.
- **Consequences:** the coverage report shows the disagreements the owner reads before acceptance (D03); before the
  similarity port lands ([0004 D05](0004-migration.md#d05)) the merge uses shared `basis` entries only and leaves the
  rest as disagreements.
- **Reconsider if:** the M0 pilot shows the second outline pass adds no item that review or the first pass's coverage
  report would not have surfaced.
- **Links:** design §16, §17; spec [R27](../specs/azvedi.spec.md).

<a id="d05"></a>
### D05 — An engine declares its level; a stamp shows one of three kinds of independence

Decision-ID: DEC-0007/D05 · Code: D-REVIEW-LEVELS

- **Scope:** which engines can give a stamp, and what a reader sees about the review behind it. Amends D02.
- **Premises:** the contract knows an engine's family, not its strength, so a weak model of another family would give the
  best stamp; on two units of the reference the weak engine noticed 3 of the 18 accepted major findings of the strong
  one, all as minor, and found 12 minor ones the strong one missed (one weak model, one triage).
- **Choice:** `[engines.<name>].level` is `verifier` or `worker`, set by the project's owner; azvedi never guesses it from
  a name. The independence of a stamp is, best first:
  1. `cross-family` — a verifier-level engine of another family;
  2. `mixed` — a verifier-level engine of the author's family in a clean context (D02) and a worker-level engine of
     another family on narrow checks with a verifiable answer, both on one digest, neither seeing the other's report;
  3. `same-family-clean` — the first half of `mixed` alone.
  A worker-level engine alone never gives a stamp; its report is kept. In `mixed` the verifier-level engine meets the
  conditions of the gate; a `contradicts` of the worker-level one blocks the stamp until the triage settles it with a
  place in the source. The status stays one word, `verified`; the kind stands next to it. A failed engine or a spent
  limit never lowers the kind: a lower one is started only by an explicit command.
- **Alternatives rejected:** (a) two kinds, `mixed` added after a measurement — the owner wants it in the design now;
  (c) no level — a weak engine can stamp.
- **Consequences:** an engine without a level cannot review for a stamp; run records carry the reviewer's level; the
  narrow checks of `mixed` are written from the reference's measurement, not before it.
- **Reconsider if:** the measurement shows that the worker-level pass adds no accepted findings to the clean-context one.
- **Links:** design §7; spec [R12](../specs/azvedi.spec.md).

<a id="d06"></a>
### D06 — A review is split into passes, and who does a pass is decided by measurement

Decision-ID: DEC-0007/D06 · Code: D-REVIEW-PASSES, D-REVIEW-MIXED

- **Scope:** how the work of one review is divided between the tool and models of different levels.
- **Premises:** the spend of a review comes from reading a large context again and again; a weak model compared quotes and
  numbers but noticed 1 of 18 known major errors ([measurement](../measurements/review.md)).
- **Choice:** four passes. (1) The tool runs the code, compares the numbers and checks that quotes are verbatim. (2) A
  worker-level model finds the place in each source, copies the quote, and compares code with text; it gives no verdict.
  (3) A verifier-level model reads the unit alone and looks for errors of reasoning. (4) A verifier-level model judges
  from the quotes whether they support the claims. Which model takes passes 2 to 4, and whether `mixed`
  ([D05](#d05)) is built, is decided from records in `docs/measurements/`: each names the exact model id, the effort and
  the harness version. The measurements are made in azvedi on units of a consuming project, and their findings go back to it.
- **Alternatives rejected:** (b) sources and code given to a worker-level model with the verdict — at 1 of 18 the major
  errors there would pass; one full pass by a strong model — the spend; `mixed` built without a measurement.
- **Consequences:** engines and models are named in the contract, never in the method; a wrongly chosen quote may mislead
  pass 4, so the share of right quotes is measured before pass 2 is trusted.
- **Reconsider if:** the logic pass over whole units finds clearly less than a full review.
- **Links:** design §7, §16; [D05](#d05), [0002 D03](0002-evidence.md#d03).

<a id="d07"></a>
### D07 — A unit's plan is checked for gaps before the text is written

Decision-ID: DEC-0007/D07 · Code: D-GAP-CHECK

- **Scope:** new units and older ones planned anew. Changes [D04](#d04) for the unit skeleton: one pass writes it, a second one looks for gaps.
- **Premises:** D04 took one pass for a skeleton because an accepted theme outline already bounds it; no outline tool is built, so nothing bounds it.
  In the reference a second strong model, writing its own list before it opened the plans, found 30 gaps in seven plans, 22 of them needed by the
  outcome, for about 22 thousand tokens a unit; adding to one finished article cost 200 thousand (new input and output, without what was
  read from the cache; corrected on 2026-12-28, the first numbers were the size of the last request).
- **Choice:** (a) every new unit; plans of one section may be checked together. The main session accepts a gap only when the outcome cannot be reached without
  it. The owner's bound: an article may be somewhat longer when that treats its topic rightly and readably, and it does not grow without end, since
  a unit covers one direction and not everything around it.
- **Alternatives rejected:** (b) on request — the gaps are found after the text is written; (c) the review alone — the same, at the dearest point.
- **Consequences:** the checker was of the planner's own model family in the trial, so gaps both share stay unseen; another family is preferred where there is one.
  Longer plans make dearer articles, and the way topics are cut into units has to be looked at again when units grow.
- **Reconsider if:** reviews go on finding missing topics, or most rows of the check are refused.
- **Links:** [D01](#d01), [0002 D13](0002-evidence.md#d13); spec [R26](../specs/azvedi.spec.md).

<a id="d08"></a>
### D08 — How a section is cut into units is looked at twice

Decision-ID: DEC-0007/D08 · Code: D-SECTION-REVIEW

- **Scope:** splitting, merging and moving the units of a section, and who decides on it.
- **Premises:** the cut into units rests on an assumption about their volume, and a check for gaps ([D07](#d07)) makes units grow. In the reference 25 of 265
  articles have over 6000 words, the longest 13.5 thousand. One unit alone does not show where its surplus could go.
- **Choice:** (a) a strong model looks at the whole section when its units are planned and again when they are written, and proposes to shorten, move, split, merge or add;
  the owner decides. The direction of the section is not widened. `check` notes an article with more words than `[check].max_words`; without the key it says nothing. Old
  sections are looked at when their turn comes.
- **Alternatives rejected:** (b) only at the plans — what grows while writing and the old articles stay unseen; (c) only on request — it is forgotten.
- **Consequences:** words do not measure readability, so the note is a reason to look and never an error. A split of a verified unit costs a new review.
- **Reconsider if:** the second look changes nothing in several sections, or sections go on growing.
- **Links:** method `section.md`; spec [R55](../specs/azvedi.spec.md).

<a id="d09"></a>
### D09 — A course is planned by the method first, by the outline tools later

Decision-ID: DEC-0007/D09 · Code: D-COURSE-SCOPE

- **Scope:** what is built now of the theme outline ([D01](#d01), [D03](#d03), [D04](#d04)), and where its result lives until the tools exist.
- **Premises:** the outline tools (`pack outline`, `coverage`, `outline.toml`) are designed and not built. The reference began a new course without them, and its session first
  gave the whole list to one model with borders of its own, which D01 and D04 exist to prevent.
- **Choice:** (a) the skill `azvedi-course` and the method page `course.md` now: two lists of topics made apart, compared with tables of contents, the owner accepts. The plan is a page
  of the project with a table that has the fields of an outline item: number, result, prerequisites, level, basis. The tools follow after a trial on the first course.
- **Alternatives rejected:** (b) all tools at once — much code before anything shows which of them is needed; (c) the skill with one list — the gaps of one model stay unseen.
- **Consequences:** coverage is compared by a model and not by a program, and units that are only planned do not appear in `azvedi plan author`. D01, D03 and D04 stay in force: this block
  sets the order of building.
- **Reconsider if:** the second list finds nothing in two courses, or a course is planned whose size a page no longer holds.
- **Links:** design §17; spec [R26, R27, R28](../specs/azvedi.spec.md); method `course.md`, `briefs/course-list.md`.
