# azvedi v1 — independent review (pi · deepseek-v4.1)

> **Archived point-in-time review.** Dispositioned in [the design](../design/azvedi.md) and ADRs [0001](../adr/0001-trust-loop.md)–[0008](../adr/0008-identity-and-language.md).

> Model: **pi / deepseek-v4.1** ·
> Commit: **fe58571** (`main`, working tree clean). Scope: `docs/` only — `docs/design/azvedi.md`, the five research
> design documents, `docs/specs/azvedi.spec.md`, `docs/adr/0001–0008` plus the ADR index, `README.md`,
> `AGENTS.md`, `_aitna/TASKS.md`. No code or tests were run and no file was edited except adding this review.
> `docs/review/` was read **after** this review's own findings were written, so the cross-check in §6 is a
> comparison, not an input.

## Verdict

The core trust loop is the strongest part of this project: a digest-bound, tool-only stamp, derived states that
nobody types, a claim-indexed evidence ladder, a minimal in-memory graph and plans that are pure functions. The ADR
format (chosen option, rejected alternatives, consequences, "reconsider if") is exemplary and is doing real work:
almost every finding of the earlier reviews is either fixed in the text or carries a recorded disposition.

The remaining defects are not architectural. They sit in three places. **First, the package↔harness boundary**: the
review-engine adapter — how an engine is invoked, what isolation capabilities it has, where the session id, the read
log and the token usage come from — is named in four places and defined in none, although four stamp-gate conditions
depend on it. **Second, the method as content**: the rubric is adopted by reference from a superseded document, and
the checklist, its adversarial variant, the outline/skeleton preambles and the label catalogue have no text and no
schema, while the method version is written into every stamp. **Third, mechanical details promised in prose but not
specified**: E5 tolerance, the machine schemas themselves, the section-level digest, the editorial batch record, the
home of effort/practice, and where spend is written.

Two structural observations follow. The M0 slice of ADR 0004 D05 is not short — it is the whole product minus two
extras, one adapter and two plan kinds — so "the shortest path to the first stamp" should be cut again. And the
design's headline ("a status that cannot lie") is stronger than the mechanism: what is guaranteed is that the status
cannot be hand-written and that drift is derived; independence, support and the editorial class remain model
judgements, and a cross-family run with `contaminated = unknown` may have read the author's tree.

## What is good and must not be lost

- **Derived, never typed.** `verified` = stamp record + digest match; derived words never enter a status line;
  `check` fails a hand-written `verified` and warns when a stamped line has gone stale (R5.6, R5.7, R5.9).
- **`asserted_by` separated from `extracted_by`; `gap` distinct from *unknown*; a hard cycle fails only the plans
  that touch it; `unreviewed-ordering`** — the best part of design §9.
- **Evidence matched to claim kind**, E7 never counts alone or in any number, copies of one source share a `line` id,
  R4 on `web:` keys needs an online check (design §8, ADR 0002).
- **A card is evidence material, never a verdict**; the tool derives context, span offsets and the copy's sha256, and
  a reviewer may commission its own cards under delegation (ADR 0006 D02).
- **Levels of work, tools before tokens, escalation one level on a signal, budgets that stop before the call,
  cache-stable deterministic packs** — the economy spine is right even where its numbers are not yet measured.
- **Scope as a separate verifier-level task with a package-owned preamble**; memory legitimate for scope and never
  for evidence; every item carries `basis`; coverage is a chain of checked links (design §17, ADR 0007 D01).
- **Plans by code as pure functions** with a total tie-break chain, steps explained by the targets that require them,
  blockers reported with their path, `demonstrated` never merged with `verified` (design §11).
- **Parity before removal**, a baseline on an unchanged fixture, and honestly labelled `live M1–M3` tests (ADR 0004).
- **Adopt digest v1 now**, while zero stamps exist: free today, impossible later (ADR 0001 D01).

## Findings

Locations are given by design section and requirement id rather than line, so the findings survive the next edit.

### Blockers

**F1 · The expected self-check answer is readable in the review copy; gate condition (9) is unenforceable.**
Design §7 builds the review copy "from the current covered files and the pack". A `solution.md` is a companion under
the unit folder and therefore part of the covered set — R6.5 relies on exactly that. The pack withholds the answer
(R12.3), but the file itself is in the copy, and R12.3 tests only the pack's contents. Sources, by contrast, are
deliberately kept out of the copy and served through `pack span` with a log (design §7, R30.5) — the precedent for
doing this properly already exists. Gate condition (9) then requires "the reviewer's own attempt recorded before the
reveal", but no tool event marks a reveal and nothing observes the read. One of the ten stamp conditions therefore
rests on the model's self-report.
*Fix:* exclude answer-bearing files from the copy like sources, serve them through a logged request, and have the
driver require the attempt record before it serves the first one.

**F2 · The review-engine adapter is undefined, and gate conditions (3) and (9) depend on it.**
Design §7 refers to "the adapter's isolation capabilities", "the adapter's log" and a session id; §16 rule 8
reconciles with "the provider's usage"; design §5 declares `[engines.*]` with model family, batch capability and
token budgets only. No section and no requirement defines the invocation protocol, the capability set (read log?
working-directory control? fresh process? usage reporting?), or what a harness that supplies none of it does. The
only adapters specified anywhere in the spec are the similarity decision adapter (R18) and the metrics log readers
(R20). This also collides with the harness-neutrality promise: design §16's "in a plain shell, `pack` plus
`cards verify`" cannot produce a stamp-eligible run, because R6.1/R6.11 accept only a driver-written run.
*Fix:* one short section plus one requirement: the adapter contract, the capability enum, fail-closed behaviour, and
a supported-adapter matrix (what supplies a read log, a session id, usage). This is the first thing A17.5 will hit.

**F3 · The method — the package's actual product — is its least specified artifact, while its version is stamped.**
The rubric is "adopted unchanged" from `initial-design.md` §2 (design §5), a document marked *superseded as current
truth*; the README in both languages sends the reader there for the normative criteria. The review checklist, its
adversarial variant, `method/briefs/outline.md`, `method/briefs/skeleton.md`, the skill texts and the `i18n/`
catalogue exist as names only — the closest thing to content is the six-instruction preamble in design §17. Yet
R26.4 tests that the preambles ship in the wheel, R12.5 scans them for model names, and `method-changed` (ADR 0001
D03) needs a "declared-breaking rubric change" whose declaration mechanism appears nowhere.
*Fix:* make the method a normative text inside the package (rubric, checklist, adversarial variant, two preambles,
label-catalogue schema), versioned with a declared breaking marker, and stop referring to a superseded document for
the rubric.

**F4 · The machine schemas are named but not specified.**
Design §5 requires "a schema shipped in `templates/schemas/`" for every record; R1.5 and R1.6 assert only that a
schema exists and validates. The actual field set of `study.toml` lives as prose across design §5, §11, §14 and §16;
`run.toml` and `result.toml` as prose in §7 and R30; `outline.toml`, its acceptance record and the learner state
likewise. Enum values (dispositions, change classes, kinds of work) are scattered. A17.2 will therefore begin by
inventing the schemas, and whatever is invented becomes the decision — which is the "one owner per fact" rule
inverted.
*Fix:* attach the schema content to the design as normative data before the spec is accepted, or narrow R1 to "the
schemas are the normative tables of design §5/§7/§17".

**F5 · E5 tolerance has no declared home, and `[execution]` is singular while the gate is per claim.**
Design §5 declares `[execution]` as command, inputs, timeout, environment and network policy — no tolerance; §8 says
"E5 (generator, inputs, tolerance)"; gate condition (7) and R31 require "a result within tolerance"; R31.5 speaks of
"the generator" lacking its own `[execution]` entry, which presumes more than one. From the text it is impossible to
say where the tolerance lives or how many execution entries a unit carries, so the computed-claim stamp cannot be
implemented consistently.
*Fix:* declare tolerance per computed claim (or per generator record), define the record set (`[execution.<id>]`),
and let the claim inventory name which one verifies it.

### Important

**F6 · The section/theme digest contradicts the aggregation rule.**
Design §6: a section is verified when "its own digest is stamped and every child is verified". The covered set is
"every file under the unit folder minus the contract's exclusion globs for its kind" (§6). A section folder contains
its unit folders, so any child edit changes the section's digest, invalidating the section's own stamp on every child
edit and making the aggregation rule in practice unreachable. R5.3 only counts children; no requirement pins the
section's digest scope.
*Fix:* a section or theme digest covers only its own files and excludes child unit subtrees by construction, not by a
consumer-maintained glob.

**F7 · Cross-unit references are a third staleness axis with no state.**
The digest covers only the unit folder. `check` validates links and anchors across the tree (gate condition (4)) at
review time; nothing re-evaluates them later. A stamped unit whose "see unit X" target is moved, renamed, or whose
target heading changes stays `verified` while `check` is red repository-wide. The design already names this class for
the future vocabulary ("extends the precedent of `digest-basis-changed` to check inputs", §9, post-pilot) but v1 has
no state and no requirement for it.
*Fix for v1:* include resolved link-target digests in the stamp or basis, or derive a unit-level
`check-input-changed`. Either way, record the defect if it is deferred.

**F8 · No requirement gates the rubric's presence.**
Design §16's `tool` row lists "presence of rubric sections" as decidable by code, and ADR 0004 D02 describes a rubric
check reading rubric parts through marker ids. But R13 (`check`) covers links, anchors, terms, rule anchors, keys,
labels, the single status line and alias collisions — no rubric — and the stamp gate has no rubric condition. An
article missing its self-check, example or outcome can pass `check` and be stamped.
*Fix:* add the rubric-parts check to R13 with a scenario for a missing part, and let broken rubric coverage block the
stamp.

**F9 · The editorial batch contradicts the single `unit id` of `run.toml`.**
ADR 0001 D06 and design §6/§7 allow "one diff or a declared batch, each bound base → target", R7.6 tests a batch of
two diffs and a unit whose current digest is neither target — but R30's `run.toml` carries one `unit id`, and gate
condition (2) compares "base digest = stamped digest" for a single pair. Either a batch lives inside one unit (then
R7.6 is wrong) or the run record needs a list of per-unit `base → target` pairs and the gate needs to read it. This
drift was introduced by the batching fix itself.
*Fix:* bind the batch in `run.toml` as a list of `(unit id, base digest, target digest)`, and state that gate (2)
checks every element.

**F10 · Spend has no record, and the pilot is defined by it; the author's family comes from that record too.**
Design §16 rule 8 says spend is recorded by level and kind (§13); §13 ships "collectors and formats"; but `run.toml`
(§7, R30) has no spend field and no spend schema is named. ADR 0004 D05 defers "measurement adapters" until after the
first stamps, while the M0 pilot is defined as spend by level and kind (design §15 step 4, R20.2, R21.5) and the
budget defaults come only from it. The same deferral bites independence: the run records the author's engine and
family "from the authoring spend record of §13, else the contract's author-level family marked `assumed`" (§7) — for
the first stamps that record does not exist, so every first stamp will carry `assumed`.
*Fix:* put a minimal spend block in `run.toml` (level, kind, input, cached input, output, reservation, escalation
trigger) inside the M0 slice; keep the collectors post-stamp.

**F11 · Effort and goal-specific practice have no declared home.**
Design §11 says "effort estimates are declared per unit (minutes, optional)", but neither the contract's declared
fields (§5) nor the skeleton's contents (§17) carry effort. "Goal-specific practice" is both a by-date budget line
and a source of `demonstrated` (§11), yet no artifact declares practice tasks: the article rubric and the skeleton
know only the self-check. The by-date plan and readiness therefore read data with no schema. Backlog A4 is honestly
"partial" — what is open is precisely the *location*.
*Fix:* declare effort in the skeleton (per unit, optional) with an optional contract default, and add a practice-task
declaration (or fold practice into the self-check and say so).

**F12 · Hunks computed over normalised content do not map back to the working file.**
Design §7 gives a `change` pack "tool-computed hunks over normalised content"; §16 rule 6 has the tool apply "an
approved hunk exactly" to the unit; R23.5 requires that a hunk applies "to its declared span only". Normalisation
collapses intra-paragraph whitespace (§6), so canonical spans do not correspond to raw byte ranges, and the stored
snapshot is normalised as well. Nothing defines the mapping, so a naive implementation will either fail to apply an
approved hunk or apply it at the wrong offset.
*Fix:* define the representation hunks are computed in and the mapping to the raw file, or compute hunks over a
line-anchored canonical form and keep the raw span alongside.

### Minor

- **F13 · `--ack-edges all` against the "never in a bulk pass" guardrail.** Design §9's guardrails say declarations
  "arrive on write or re-review and never in a bulk pass"; §17 and D-OUTLINE-ACCEPT provide `--ack-edges all|<ids>`
  and `--ack-memory all|<ids>`. Decide whether bulk *acknowledgement* is allowed (then soften the guardrail) or
  `all` goes.
- **F14 · The stamp predicate drifted after dispositioning.** Design §6's condition (10) is "every hunk has a
  disposition and the impact set was in the pack"; R6 (10) adds `impact_bounded = yes`; ADR 0001 D04 keeps the older
  wording. R10.4 adds a `label.corroborated` condition the enumerated gate does not carry. `coverage_confirmed` is a
  `result.toml` field in §7 and is read by §17's delivery section, but R30's field list omits it and no gate condition
  reads it. The design demands "one predicate, each failure naming its condition" — so the predicate must be one
  text.
- **F15 · Spec hygiene.** R30 sits between R12 and R13; R28.4 no longer exists (renumbered to R29.4, and the earlier
  reviews still cite R28.4); several `unit` tests are integration facts (R12.6 fresh process, R26.1 session id
  different from the orchestrator's, R19.4 wrappers, R26.4 wheel); R8.2 names checks, review and metrics but not the
  reader, while design §8 says one grammar serves "checks, review, metrics and the reader"; the `capture` skill and
  its holding pen are covered by no requirement (only `placement` in R18.1); "new signal" (a pack refusal, §7) and
  the contents of a `pre-check` pack are undefined.
- **F16 · `i18n` ambiguity.** Design §4 forbids a built-in fallback for material ("a missing label ... fails
  `check`") in the same paragraph that says the package "ships an English catalogue that a consumer may extend or
  replace". Extending the English catalogue *is* a fallback for material. Say instead that the catalogue is selected
  by `[language].texts` and is never mixed.
- **F17 · Document hygiene.** Five superseded design documents (1 730 lines) remain; three still carry their own
  "open decisions" lists (`D-BUILD-TRIGGER`, `D-GRAPH-VERB`, `D-STAMP-NODESET`, `D-ANCHOR`, `D-VOCAB`, `D-TOL`, …)
  that `azvedi.md` never dispositions, although it states "No design code is open" and disposes only backlog codes
  A2–A16. The README routes the normative rubric and the learning method into superseded documents. This is the exact
  failure mode design §2 records ("several are referenced as settled while still open"), still live in the research
  layer. Also `_aitna/TASKS.md` still lists A1 and C1 as `active` although both are done, and no CI job runs the
  tests every requirement names.

## Strategic observations

- **The slice is not the shortest path.** ADR 0004 D05 promises the shortest path to the first stamp, but the M0
  slice contains: contract and schemas, digest (including a stdlib Markdown canonicaliser), status, sources (grammar,
  manifest, cache, resolver, refresh), cards, the evidence gate, checks, the review driver with isolation and
  contamination, six pack modes, budgets with reservation, the E5 sandbox, triage, snapshots, the stamp gate,
  outline/skeleton packs, coverage with acceptance, and the study and author plans. That is the whole product minus
  two extras, one adapter and two plan kinds. A defensible first stamp is smaller: one unit, one engine, `full` packs
  only, no budgets or escalation, no coverage command, no plans.
- **Corpus economics are not estimated.** 257 units, 2 with a self-check. Every stamp needs re-authoring to the
  rubric plus a claim inventory plus cards plus an independent pass; the pilot measures at most one unit per goal and
  the corpus path is never costed. The practical v1 outcome is a handful of `verified` units inside a mostly `draft`
  corpus (plans include drafts by default). That is a fine outcome — but it should be stated, or "a status you can't
  lie to" will be read as "the corpus is checked".
- **State the guarantee at the level the mechanism reaches.** What is guaranteed: the status cannot be typed, drift
  is derived, the review was produced by the driver from a bounded copy, and what the reviewer read is recorded.
  What is not: that the review was independent in practice (`contaminated = unknown` is accepted for cross-family),
  that the evidence supports the claim, or that the editorial class is right. Design §1's headline overreaches the
  mechanism; the body mostly does not.
- **Independence may not be reachable in practice.** For a single-vendor consumer, `same-family-clean` with no read
  log is `unknown`, and `unknown` refuses the stamp, so the loop stalls until a CLI of another family is wired. The
  design admits this in ADR 0007 D02's "reconsider if", but v1 has no adapter matrix (F2) saying which harnesses can
  produce a stamp at all — and that determines whether the first stamp is possible.
- **The economy machinery is speculative surface for M0.** Budgets, reservation and escalation are built before any
  measured number exists, and the numbers come from the pilot that the same slice must run. Record spend first
  (F10), keep the rest immediately after the first stamp.

## Cross-check with the earlier reviews (read after the findings above)

All four are point-in-time at `885436c` / `ba0b2d6`; the design has moved substantially since. What remains live:

| Review | Yield | Still live after dispositioning |
|---|---|---|
| `2026-12-06-design-review` | three findings (role-owned goals and conditional prerequisites, graph input freshness, by-date budget plus `demonstrated`) — all landed in §9/§11 | nothing |
| `2026-12-06-project-review` (qwen4-max) | code findings F1–F4 plus the design analysis; A2–A7 answered in §11, A10–A16 answered in §6 | **F1 (CI runs neither tests nor lint) and F2 (TASKS A1/C1 active) are still open**; A8/A9 deferred; the residual risk at the editorial boundary is now the accepted design (four eyes plus tool hunks), not a gap |
| `…-v1-review-qwen4` | 24 findings; both blockers (machine claim inventory, covered hunks and impact set) closed; R24.5, `independence` in R6, `update` vs `migrate`, freshness, covered set, cross-language coverage, disposition enum, README drift all closed | #8/#11: briefs remain abstractive and advisory while ADR 0006 D02 still titles the rule "tool-verifiable facts" (overclaim); #13: `AGENTS.md` still says a human accepts skeleton-level inputs, while §17 gives the skeleton to the orchestrator; #19: backlog and CI; #21: R18.2/R18.4 still test an adapter for a module that exists only as a design; #15: test classes partly |
| `…-v1-review-codex-sol` | 17 findings, almost all closed (digest framing, typed gate, full sha256 binding, `partial` rows, card context, impact set, budget reservation, coverage inventory, language, plans, parity, attachment, spec/test allocation, README) | #6, the "solution remains readable if mounted" half → **F1 here, unaddressed**; #12, "first stamps precede measurement" → **F10** |
| `…-v1-review-opencode-deepseek-v4.1` | 23 findings; the blockers (open decisions, R24.5, claim model, provenance, digest basis) closed; E5 sandbox closed by R31; the embedding addendum landed in §10 | #20, normative schemas → **F4**; #22, spec and test hygiene → **F15**; #5 residual (rows in `result.toml` are model-written) is accepted by design |

Not raised by any earlier review and found here: F5 (E5 tolerance and a singular `[execution]`), F6 (section digest
versus aggregation), F7 (cross-unit references), F8 (the rubric gates nothing), F9 (editorial batch versus
`run.toml`), F11 (effort and practice without a home), F12 (hunk mapping), F13 (bulk acknowledgement versus the
guardrail), F14 (predicate drift), F3/F4 (method and schemas as content), F2 (the engine adapter as an interface),
F10 (where spend is written). Some are recent, introduced by the fixes themselves (F9, F14); others are systemic (F2,
F3, F4).

Assessment of the reviews themselves: qwen4 and deepseek have the widest yield and the sharpest blockers; codex-sol is
the most precise on the gate's mechanics; the project review is the strongest on economics and plan algorithms; the
design review is short and fully absorbed. The shared weakness of all four is that they judge the design's prose and
almost never test the *implementability* of its formats — schemas, the engine adapter, the method's content — which
is the blind spot design §16 itself warns about.

## Recommendation

Order of action before the specification is accepted:

1. Define the review-engine adapter and its capability matrix (F2); F1 follows from it (answer files out of the
   copy, served and logged; attempt recorded before the reveal).
2. Fix the predicate: one text for design §6, R6, ADR 0001 D04, R10.4, and a rubric-parts condition (F14, F8).
3. Publish the method as content — rubric, checklist, adversarial variant, preambles, catalogue schema, breaking
   marker (F3) — and the machine schemas (F4), including tolerance per execution record (F5), the editorial batch
   list (F9), the spend block (F10), effort and practice (F11).
4. Settle the section digest (F6) and either handle or explicitly defer cross-unit link staleness (F7); define the
   hunk representation and its mapping to the raw file (F12).
5. Cut the M0 slice again to one unit, one engine, one mode, one plan; record spend from the first run (F10).
6. Housekeeping: renumber and re-tag the spec (F15), resolve the `i18n` wording (F16), add a disposition table for
   every `D-*` in the five research documents and stop routing the rubric through superseded text (F17), refresh
   `_aitna/TASKS.md` and add the pytest/ruff CI job (C2).
