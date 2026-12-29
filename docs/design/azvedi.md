# azvedi — the consolidated design

> **Stage: accepted.** Specification: [azvedi.spec.md](../specs/azvedi.spec.md).
> Plan: `_aitna/.ergon/A17-azvedi-v1/PLAN.md` (local, by akmon's method of work). Accepted commitments live in the
> thematic ADRs [0001](../adr/0001-trust-loop.md)–[0008](../adr/0008-identity-and-language.md) (§ Decisions taken); this file
> keeps the structure and the reasoning.
>
> **Supersedes as the owner of current truth:** [initial-design](initial-design.md),
> [learning-method](learning-method.md), [study-graph](study-graph.md), [graph-pipeline](graph-pipeline.md),
> [declaration-forms](declaration-forms.md). Those files stay as research and rationale; where they disagree with this
> file, this file wins. Inputs consolidated here: the two reviews in [docs/review/](../review/), the independent
> design review, the reference-code inventory, the reference-corpus measurement of this revision (§2) and the four
> external reviews of v1, whose accepted findings are folded in here.

## 1. The problem

**azvedi is a Python development dependency that turns a learning goal into trustworthy study material and a
personal plan.** A consuming project owns the subject, its goals, its sources and the learner's state; azvedi owns the
method and the tools: an article rubric, evidence and review rules, a tool-only stamp bound to a content digest,
checks, a planner, and optional reader and chart extras. Material may be written in any language.

**The single core value is a status that cannot lie:** a study unit becomes `verified` only when the tool binds an
independent review of the exact content and its evidence to that content's digest, and any later change of the text
or of the evidence is *derived* as "changed after review" — nobody types it. The guarantee is stated at the level the
mechanism reaches: the status cannot be hand-written, drift is derived, the review was produced by the driver from a
bounded copy, and what the reviewer read and was served is recorded. Whether the review was independent in practice,
whether the evidence supports the claim and whether a change was editorial remain judgements — recorded, attributed
and checkable afterwards, not proven by the tool. Everything else is built on that loop:

| Tier | Capability | Why it exists |
|---|---|---|
| Core loop | contract, digest/status/stamp, review driver, evidence/sources, checks | the trust loop itself |
| Core value | study, revision, author and by-date plans over a minimal prerequisite graph | turns material state into what to do next |
| Optional | similarity/decision adapter (§10), measurements (§13) | proposals and cost visibility; never authority |
| Cross-cutting | token economy (§16): tools before tokens, workers execute, a verifier orchestrates | generation is the dominant running cost |
| Extras | reader, charts | consumer comfort; most consumer-specific code |

The first consumer is the reference project `exam_preparing` (private). Its corpus is the delta base (§2); the
package must become its dependency without loss, and must not encode anything specific to it (subject, language,
layout, model names, harness).

## 2. Current truth — the delta base

Measured on the reference at commit `01e8355`, and on this repository's design docs before this revision.

| Fact | Owner | Where |
|---|---|---|
| 257 study units (subtopics), 111 sections, 10 themes; **all 378 status lines are draft; zero stamps** on any branch (only `main` exists) | reference | `content_review.py status`; the only "verified" line is an example in its design 0003:59 |
| Learner state is empty (`units = {}`) — no reading history to migrate | reference | `_prep/state.json` |
| 88 units declare prerequisites under two disjoint labels (45 English, 43 Russian) | reference | README headers |
| 2 units carry a self-check section; 95 carry a goal-practice question block | reference | README headings |
| Fingerprint `rev` = sha256[:8] over unit files, Markdown whitespace-collapsed, status line removed by a Russian regex; no golden values in tests | reference | `_tools/review/content_review.py:381-453` |
| Three different unit models (review tool, reader, roadmap) | reference | `discover_units`, reader tree, `roadmap._sections` |
| Source-key grammar exists in three copies; manifest rows carry `origin`/`availability`/`sha256` | reference | `check_sources.py:56-81`, `content_review.py:1496`, `m3_source_census.py:86-100` |
| Review isolation exists: engine ladder by model family, `network`/`shell`/`contaminated` header, disposable worktree, triage + source-coverage stamp gate | reference | `content_review.py:84-90, 853, 963-1056` |
| Roadmap order merges route preferences and silently drops predecessors on a cycle | reference | `_prep/roadmap.py:286-331` |
| Revision ladder `[3,7,14,30,60,120]` days, fixed boxes, duplicated in JS | reference | `_prep/server.py:97, 689-716`, `static/app.js:992` |
| Reference requires Python ≥3.14 and uses PEP 758 syntax in the reader; no CI | reference | `pyproject.toml:6`, `_prep/server.py:641, 914`, `.github/` |
| Metrics: authoring token cost from Claude Code logs (M1), source census (M3); nothing measures the learner | reference | `_tools/metrics/` |
| A seven-stage authoring pilot is in flight (two units at stage "cross-checked", two claim registers) with no recorded decision | reference | its design 0004, `docs/reviews/` |
| Open-decision lists live in four places; several are referenced as settled while still open | azvedi | the superseded docs' Open sections |

**Consequence that shapes this design:** with zero stamps and empty learner state, migration has nothing to
preserve but *statuses* (all draft), *paths* and *command behaviour*. The legacy-`rev` parity constraint carried by
the superseded docs protects no document; adopting the new digest now is free, and impossible later (D-DIGEST).

## 3. Package layout

```text
src/azvedi/
  contract/   study.toml parser, schema versions, labels and markers, unit discovery      (stdlib)
  status/     digest, status lines, derived states, aggregation, progress tables          (stdlib)
  review/     run and result schemas, review copy, modes and impact set, pack builder with
              budgets, engine driver, isolation, triage, snapshots, stamp gate            (stdlib + subprocess)
  sources/    key grammar (one copy), manifest, cache, resolver, refresh, evidence ladder
              checks, claim inventory, quote and TOC cards, coverage check, E5 sandbox     (stdlib + subprocess)
  checks/     links and anchors, term format, rule anchors, label coverage, status slot   (stdlib)
  graph/      unit, requires, gap — built in memory                                       (stdlib)
  plan/       study, revision (ladder), by-date, author plans; learner state schema       (stdlib)
  similarity/ port + stdlib lexical default; external decision-module adapter             (stdlib core)
  metrics/    harness-neutral spend records by work level and kind, source census,
              review-finding census                                                       (stdlib)
  attach/     init, sync, verify, update, migrate, record file, wrapper generation        (stdlib)
  method/     English method texts, rubric, task preambles (outline, skeleton), review
              checklist and its adversarial variant                                      (data)
  templates/  unit, brief, report, skill and harness-wrapper templates; record schemas    (data)
  i18n/       label catalogues shipped as defaults (en); consumers add their own          (data)
  reader/     extra: azvedi[reader]
  charts/     extra: azvedi[charts]
```

Changes against the superseded layout: `graph/` is added to the stdlib core; the revision ladder and route ordering
move from the reader into `plan/` (the core must not depend on an extra); `pipeline/` is dropped until a pilot shows a
staged tracker earns its upkeep (D-PILOT); `similarity/`, `metrics/` and `attach/` are named. External programs the
core calls (`git`, review engines) are runtime requirements declared in the contract, never imports.

## 4. Language neutrality

Material, plans, agent replies to the learner and the reader UI are in the learner's language; the package's working
texts are English. Nothing the tools parse depends on a natural language:

- **Every grammar key and enum is a canonical ASCII id** — status ids (`draft`, `verified`), derived ids
  (`changed-after-review`, `evidence-changed`), label ids (`label.assumption`, `label.corroborated`), marker ids
  (`marker.status`, `marker.prerequisites`, `marker.self-check`), rung, outcome and kind codes, claim ids, outline item
  ids and TOML keys.
- **Unit ids are paths and may be Unicode** (D-UNIT-PATHS): a folder may be named in the material's own script. Paths
  are NFC-normalised and compared after NFC, without case folding. Free-text fields (locators, surface text) are
  stored and compared, never parsed for meaning.
- **The consumer's contract maps ids to surface text** in its material language: status words, header markers, section
  headings the rubric requires, label text, route-file headings. One language per contract by default; a contract may
  declare several marker aliases for one id (the reference's `Prerequisites:` and `Пререквизиты:` both map to
  `marker.prerequisites`). Aliases of different ids that collide after NFC and case folding fail `check`.
- **One status slot.** An article has exactly one status line, outside code fences, located through the `marker.status`
  aliases; zero or several fail `check`, and text inside a fence is never a status line.
- **The digest is computed over canonical content**: the status line is removed through that slot, so a translation of
  status words never changes a digest.
- **Nothing is detected from wording.** Properties such as time sensitivity are declared fields (§8), never inferred
  from the text.
- **No built-in fallback language for material.** The catalogue is selected by `[language].texts` and catalogues are
  never mixed: a missing label in the selected catalogue fails `check`. The shipped English catalogue is the
  catalogue of English material, not a fallback for another language.
- Case folding (`str.casefold`) and NFC apply to ids and labels. Heading anchors follow the slug rule of the renderer
  the contract declares (`[render].slug`, default `github`), not case folding.
- **Whose language.** A consuming project runs in its user's language: its rule files, the topic part of its
  `AGENTS.md`, its review reports and its material. Only azvedi's own artifacts (method texts, templates, design, tool
  documentation) are English (D-RULES-LANG). akmon's English-artifacts rule governs development layers, not a
  consumer's study texts.

## 5. Contract and the study unit

**`study.toml`** (human-written) declares: `schema`, goal(s), material language and catalogue, layout and unit
discovery with exclusion globs per unit kind, markers, status/label text, the renderer's slug rule (`[render]`),
evidence policy (authority classes, corroboration threshold, refresh cadence per key scheme `[evidence.refresh]`,
card window), defaults of the reproduction sandbox (timeout, environment, network policy — §8), the list of units older
than the contract (`[check].legacy_units`: any other unit must have a plan), answer-bearing files per unit kind (`answers` globs, default `solution*`, §7),
engines (`[engines.<id>]`: work level — §16 `worker`, `author`, `verifier` — model family, batch capability, optional
token budgets, and the adapter with its declared capabilities, §7), ladder, planning budget, a default effort per unit
kind (§11), tracks (`[plan.tracks.<id>]` with goal, conditions, targets, priorities and an optional
route; a default track). A `schema` integer versions it;
`azvedi migrate` shows a registered migration as a diff and `--apply` writes it; every tool refuses an unknown schema,
and `update` never writes the contract. **`.azvedi.toml`** (tool-written) records version, mount
mode, materialised files with hashes and the digest generation in use. Themes live only in the rules map.

**Goals** are one enum across docs: `learn`, `exam`, `interview`, `field-entry`, each optionally with a deadline; plan
kinds are `study`, `revision`, `by-date`, `author`.

**Unit discovery is declared, not hard-coded.** The contract lists unit roots as glob patterns with a kind (`unit`,
`section`, `theme`) and exclusions; the reference's three layouts (`<theme>/questions/<section>/<unit>`,
`cfa/l<N>/<volume>/<reading>`, section/theme summaries) are expressed as data. A **unit id** is the unit's path
relative to the project root (POSIX, NFC, any script — §4); a contract may declare a stable alias map so a move keeps
history. All tools —
review, reader, plans — use the same discovery.

**A study unit** gives the learner one observable outcome and is scheduled, reviewed and stamped as a whole. Its
article (`README.md` in the unit folder) carries: outcome and prerequisites; explanation with conditions and limits;
a representative example; a self-check with an expected answer (the answer may be a separate `solution` file so a
reviewer and a learner can attempt it first); evidence near each key claim. Companions (solutions, code, data
locators, charts) that serve the same outcome belong to the unit digest: every file under the unit folder is covered
unless the contract's exclusion globs for its kind leave it out, so a new companion is covered without anyone deciding
it. Exploratory material sits visibly outside the unit folder or under a declared exclusion. A separately assessable
outcome is a separate unit.

**Where a part ends.** A line carries a marker when it starts with an alias that ends there at a word boundary; the
longest alias wins, and a heading's number is ignored. A heading opens a part up to the next marker or the next heading
of its level or higher; any other marker line opens a part up to the end of its paragraph, its own text included. A part
may occur several times and is empty only when all its occurrences are.

**Prerequisites have one owner:** the plan (`[plan]` of `README.toml`) where it exists, by unit id, and the article must link each of them; in an
older unit the article's links are the only declaration.

**The rubric** (normative here until the method split moves it into `method/`, which then owns it and this section
links to it). Each part is located through its marker id (§4), never through a fixed heading:

| Part (marker id) | Required | Acceptance criterion |
|---|---|---|
| Outcome and prerequisites (`marker.outcome`, `marker.prerequisites`) | yes | States what the learner will explain, calculate, diagnose or decide, and names every prerequisite the explanation relies on; a reviewer can tell whether the task was completed. |
| Explanation and limits (`marker.explanation`) | yes | Defines the terms the task needs, explains the reasoning, and keeps assumptions and limits next to the rule; every condition, sign, unit or convention that changes the result is preserved. |
| Representative example (`marker.example`) | yes | Shows the input or situation, the reasoning and the result; says whether a practical example is synthetic, measured, historical or a heuristic where that changes the takeaway; includes a boundary or counterexample where it prevents a likely wrong conclusion. |
| Self-check and expected answer (`marker.self-check`) | yes | Asks the learner to apply the idea to a changed input or a nearby case, in the form the goal needs (spoken answer with a follow-up that changes an assumption, timed worked problem, case decision with a next action, chosen task); the answer carries enough reasoning to diagnose a mistake and may be a separate answer-bearing file. |
| Evidence for key claims | yes | Support sits next to each key claim and is bound to the claim inventory (§8); a computed result gives inputs and a derivation or its execution record, so reproduction is distinguished from independent confirmation. |
| Goal practice (`marker.practice`) | no | Goal-specific tasks beyond the self-check (the reference's question blocks); when present, each task is answerable from the unit and its prerequisites. |

The rubric is the same for every goal; only the self-check form follows the goal. An illustration earns its place
when it helps the learner do the task. `check` fails a unit missing a required part and a marker whose part is
empty (spec R13), for every unit or, with `[check].rubric = "with-skeleton"`, for units that have a plan
(D-A17-FAST); a missing, unsolvable or misleading self-check, a material error or an unsupported
outcome-required claim is a blocking review finding (§6). The layout rules (one article per unit, companions in the
unit folder, a separately assessable outcome as a separate unit, section pages as navigation) are those of this
section; the superseded initial design keeps only their worked examples.

**Method version.** The method (rubric, review checklist and its adversarial variant, the outline and skeleton
preambles, the label-catalogue schema) carries one version and a declared `breaking` flag per release in its
manifest; a stamp records the version, and a later release flagged `breaking` for a part the unit is reviewed against
derives `method-changed` (D-METHOD-VERSION).

**Machine records.** Every record a tool reads has a schema shipped in `templates/schemas/` and validated by the
stdlib parser: `study.toml`, `.azvedi.toml`, the skeleton's claim block (§8), quote and TOC cards (§16, §17), the
review run and result (§7), `outline.toml` and its acceptance record (§17), learner state (§11). Prose around them is
never parsed. The schemas are the first deliverable of the contract step of the plan: drafted from the fields this
design names, accepted by the owner as a data-shape decision before code reads them, and from then on the owner of
their field sets. The closed enumerations they use are fixed here:

- independence `cross-family|mixed|same-family-clean`; contamination `no|yes|unknown`; review mode as in §7;
- finding severity `blocking|major|minor`; finding origin `introduced|worsened|pre-existing`; disposition
  `fixed|rejected|deferred`; change class `editorial|substantive`;
- evidence kinds `E1`–`E7`; rungs `R0`–`R5`; row outcome `supports|contradicts|partial|not-opened`; access
  `card|span|full`; address status as in §8;
- work levels `tool|worker|author|verifier` and the kinds of work of §16; spend source `reported|estimated`;
- attempt result `completed|needs-repeat|not-attempted`; `asserted_by` `human|model-proposed`; `extracted_by`
  `parser|model-with-quote`.

**Existing reference units do not meet the rubric** (2 of 257 have a self-check). Their first stamp therefore needs
re-authoring, not migration (D-RUBRIC-MAP decides whether existing blocks map onto rubric parts).

## 6. Digest, status and stamp

- **Digest v1** (D-DIGEST): sha256 over a canonical byte stream of the unit's covered files.
  - *Records:* files sorted by NFC unit-relative POSIX path in code-point order; each record is the 8-byte big-endian
    length of the UTF-8 path, the path, the 8-byte length of the content, the content.
  - *Content:* UTF-8, NFC, BOM removed, line endings LF. Markdown keeps its block structure (headings, list items,
    fences, tables) and collapses intra-paragraph whitespace runs to one space, except inside inline code spans; a hard
    line break (two trailing spaces or a backslash) is kept as a canonical marker; fenced code is kept exactly. Code
    and data keep their exact bytes after LF. Binary files are hashed raw.
    Where joining two lines could hide a change (table rows, raw HTML, indented code) each line is kept as written.
  - *Removed:* the single status line (§4) and tool-generated blocks from `<!-- azvedi:generated -->` to
    `<!-- /azvedi:generated -->`; a block that is never closed is not removed. Nothing else is excluded metadata.
  - *Covered set:* every file under the unit folder minus the contract's exclusion globs (`digest_exclude` of the
    unit's kind; by default hidden files and `__pycache__`; a consumer adds what its code generates, for example
    `charts/*.png`) and minus the subtrees of
    descendant units that discovery found (a section or theme covers only its own files, by construction, not by a
    consumer-maintained glob); a new or removed file changes the digest. Paths are unit-relative, so a move keeps the
    digest and the stamp; links must resolve, and prerequisites that name the old id need an alias-map entry.
  - *Basis:* the stamp records the generation (`d1`) and a basis hash over the digest-relevant contract keys (status
    aliases, exclusion globs). Golden digests are pinned in tests.
- **Status ids:** `draft` (author writes), `verified` (tool writes), and derived ones nobody writes:
  `changed-after-review` (digest differs); `evidence-changed` (digest equal, a bound evidence id differs);
  `evidence-stale` (a bound key's refresh cadence elapsed without a refresh, §8); `digest-basis-changed` (the installed
  generation or the contract's digest basis differs from the recorded one); `method-changed` (informational: the
  method version recorded at stamp is older than the installed one and the rubric changed in a declared-breaking way).
  Under `digest-basis-changed` the package still compares under the recorded generation and aliases (it keeps every
  generation it has shipped); `restamp --basis` rebinds to the current basis without a review only when the digest
  under the recorded basis still matches.
- **Derived, never typed.** `verified` comes from the stamp record plus a digest match, never from the written status
  line. Only `draft` is hand-written: `check` fails a `verified` word with no stamp record and any derived word in a
  status line, and warns, naming the derived state, when a stamped unit's line still says `verified` after a change.
- **Where the stamp lives** (D-REVIEW-RECORDS). `stamp` writes one file beside the article, named after it: `README.md`
  has `README.toml`, with the accepted digest and its basis, the reviewer, the evidence of every claim, and the
  rejected and deferred remarks. The status line reads `**Status:** verified — 2026-12-25 · codex · `4fb19970c6fe``: date,
  reviewer engine, the first 12 digits of the digest. `status` and `check` compare the current digest with the full one in
  the file. A line with no such file, or with other digits, is no stamp. Line and file are outside the digest and move
  with the article; the run folders stay in `.azvedi/reviews/`, out of git.
- **The stamp and its run record:** date, unit id, digest generation and value, the basis (the keys themselves, so that
  the old digest can be recomputed after they change), covered paths, the review run (§7),
  independence, author and reviewer engine and family, pack digest, base digest for change reviews, evidence ids per
  accepted key claim, method version. Every run stores the normalised covered content it reviewed as a snapshot
  (consumer state), the base of a later change review; a stamp may rest on a chain of such runs (D-CHANGE-BASE).
- **Stamp gate** (D-STAMP-GATE) — one predicate for `stamp` and `restamp`; each failure names its condition:
  1. a run written by the driver (§7) in a stamp-eligible mode (never `pre-check`);
  2. the reviewed digest equals the current one, and in the change, evidence and editorial modes the base digest
     equals the stamped one — for an editorial batch, for every `(unit id, base, target)` element of the run;
  3. independence and contamination meet §7;
  4. `check` was green at the reviewed digest, including the rubric parts (§5) and the labels each accepted row
     requires (`label.corroborated` for R4, `label.unresolved` for R5);
  5. the reviewer confirmed the claim inventory complete (§8); every outcome-required claim has a row with outcome
     `supports` at a rung and evidence kind its claim kind allows, with `access` meeting D-CARDS, and R4 `web:` lines
     checked online. `partial`, `contradicts` and `not-opened` never accept: the claim is narrowed and re-reviewed;
  6. no blocking finding (one the reviewer marks as affecting the outcome or an outcome-required claim) is open — it is
     `fixed`, proven by a later change review; every major finding has a disposition `fixed|rejected|deferred` with a
     reason, written by the verifier-level triage and never by the author engine;
  7. every claim planned at E5 has a passing rerun record (§8), the execution of record;
  8. the offline conditions (§8) hold;
  9. no answer-bearing file was in the review copy, and where the unit has one, the driver's log shows the reviewer's
     attempt recorded before the answer was served (§7);
  10. in a change mode, every tool-computed hunk has a disposition, the impact set (§7) was in the pack and the
      reviewer answered `impact_bounded = yes`.

  `coverage_confirmed` (§7) is reported, not gated: an article that does not deliver its outcome fails through a
  blocking finding (6).
- **Editorial vs substantive change.** Only the removed parts above may change without a status change. Any other
  change derives `changed-after-review`; `restamp --editorial` binds the new digest only after an independent
  confirmation of the diff's class (the `editorial` mode of §7, D-EDITORIAL) and records the reason. One confirming
  run may cover a declared batch of diffs across units; `run.toml` lists each as `(unit id, base digest, target
  digest)` and `restamp --editorial` rebinds only the units whose element passes.
- **Cross-unit references.** A link or anchor into another unit is checked by `check` at the reviewed digest (4), and
  the digest does not cover the target. When a target later moves or its heading changes, the unit stays `verified`;
  `check` is red repository-wide and `status` lists the stamped units with broken outbound references as a warning.
  Binding the resolved target digests into the stamp is deferred with the post-pilot check inputs (§9 item 2).
- **Aggregation.** A section or theme is verified when its own digest — over its own files only — is stamped and
  every child is verified; progress tables are generated blocks, never hand-edited.

## 7. Independent review

A review is a clean-context pass at the `verifier` level (§16). The driver chooses the engine from the contract's
ladder in order of **independence**:

1. `cross-family` (the default): a `verifier`-level engine of a model family other than the author's.
2. `mixed` (ADR 0007 D05): the next kind plus a `worker`-level engine of another family on narrow checks, both on one
   digest. The narrow checks are written after the reference's measurement.
3. `same-family-clean`: used when the contract declares no verifier-level engine of another family. The engine is
   of the author's family but runs in a fresh context: a new process or session with no author transcript, memory,
   scratch area or prior report, and only the review pack as input. It runs the adversarial variant of the checklist
   to offset blind spots the two models share.

The contract states each engine's `level`; a `worker`-level engine alone never gives a stamp, and a failed engine is never
replaced by the tool.

A same-family engine inside the author's context is never a review. The run and the stamp record `independence`. A
`same-family-clean` stamp is a full stamp; `status --independence` lists such units, so an `upgrade` review can follow
once a cross-family engine is available. Where both kinds are possible, the M0 pilot compares their yield.

- **The review run** (D-REVIEW-RECORD) has two parts. `run.toml` is written only by the driver: run id, mode, unit id
  (in the editorial mode, the list of `(unit id, base, target)` elements), base and reviewed digests, pack and
  checklist digests, method version, the author's engine and family (from the authoring spend record of §13, else the
  contract's author-level family marked `assumed` — the case for the first stamps, before measurement adapters exist),
  the reviewer's engine and family, independence, session id, the adapter's declared and shown capabilities, the
  source spans the driver served per key, the self-check attempt record and the answer reveals with their order, the
  E5 rerun records, the `check` result, `contaminated`, and a spend block (per call: level, kind, engine, input,
  cached input, output, reservation, source `reported|estimated`, escalation trigger). `result.toml` is the
  reviewer's structured output, validated against its schema: findings (capped; severity; introduced, worsened or
  pre-existing; blocking or not), the sources-checked rows (§8), hunk dispositions, `inventory_complete`,
  `impact_bounded`, `coverage_confirmed` (the article delivers its outline item's outcome at the goal's depth, §17;
  reported, not gated), the self-check attempt and, in the editorial mode, the class confirmation. `report.md` is
  rendered from both. `stamp` accepts only a run the driver wrote. Pedagogical judgement stays in the findings; the
  tool validates only mechanics.
- **Review copy.** The tool builds it in a temporary directory from the current covered files and the pack — not a git
  checkout, so uncommitted edits are reviewed as they are, and no prior report, scratch area or consumer instruction
  file beyond the materialised method is present. Sources are not in the copy: the reviewer asks the tool for a span
  (`azvedi pack span <key> <locator>`), and the driver logs what it served, so `access` (§8) is derived, never written
  by the reviewer. Answer-bearing files (the contract's `answers` globs) are not in the copy either: the reviewer
  submits its own attempt (`azvedi pack attempt <run> <file>`), which the driver records with its digest, and only
  then does `azvedi pack reveal <run>` serve the answers, logged in order.
- **Contamination** is `no` when the adapter's log shows reads only inside the copy, `yes` on a forbidden read, and
  `unknown` when the adapter keeps no read log. `yes` refuses any stamp; `unknown` refuses a `same-family-clean`
  stamp and is recorded for `cross-family`.
- **Engine adapter** (D-ENGINE-ADAPTER). The driver never calls a model API itself: it runs the adapter command the
  contract declares for the engine, a plain process given the pack, the copy directory and the run directory, which
  writes the reviewer's output to the run directory. The adapter declares its capabilities from a closed set:
  `fresh_process` (no inherited session, transcript or memory), `cwd_confined` (the engine's working directory is the
  copy), `read_log` (every file read and tool call, written to the run directory), `session_id`, `usage` (token counts
  per call). A declared capability is shown by its output or the run fails; an undeclared one counts as absent.
  Absence fails closed: no `read_log` makes contamination `unknown`; no `usage` records the reservation as spend,
  marked `estimated`. A stamp-eligible run needs `fresh_process` and `cwd_confined`; `same-family-clean` also needs
  `read_log` and `session_id`; without them the run is `pre-check` at most. `azvedi engines` prints, for each declared
  engine, its capabilities and the highest independence it can reach; the package ships adapter templates per
  supported harness with their capabilities stated, and none is required.
- **Prompt pack:** built by the tool to a budget in a cache-stable order (§16): method checklist, applicable rules, the
  unit's files, its skeleton and claim inventory, the quote cards of its key claims and a list of cited keys and
  outcome-required claims that have no card. The expected self-check answer is withheld: an answer in a separate
  file is served only after the attempt (above); an answer inside the article is a rubric defect for a unit whose
  goal needs a blind attempt, and a finding.
- **Modes** (D-REVIEW-MODES):

  | Mode | When | Pack |
  |---|---|---|
  | `full` | first review, or a change whose impact cannot be bounded | the whole unit |
  | `change` | the text changed since an earlier run, stamped or not, that stored a snapshot | base snapshot, tool-computed hunks over normalised content, the impact set, the previous findings and dispositions extracted verbatim by the tool |
  | `evidence` | `evidence-changed` or `evidence-stale` at an unchanged text digest | the affected claims, their cards and rows |
  | `upgrade` | a `same-family-clean` stamp and an engine of higher independence | the whole unit |
  | `editorial` | `restamp --editorial` | one diff or a declared batch, each bound base → target |
  | `pre-check` | before any stamp-eligible pass | the unit's files, its skeleton and claim inventory, and the tool results with every check warning; the checklist's mechanical part only; never stamps |

  A pack for a stamped digest is refused only in `full` or `change` mode at the same or lower independence with no new
  signal. A new signal is one of: a changed method or checklist digest, a changed bound evidence id, a finding the
  owner opened against the stamped digest, or an engine of higher independence. Without a base snapshot `change` is
  refused and a `full` review runs.
- **Impact set** (tool-computed): sections that contain a hunk; claims whose text, row or bound evidence changed;
  claims whose `depends_on` (§8) reaches a changed claim; the outcome, example and self-check sections always. The
  reviewer may widen it and answers `impact_bounded`; `no` requires a `full` review.
- **Proportionality:** one independent pass by default; a second reviewer or specialist for a named unresolved
  question. Whether a second pass earns its cost is measured in the M0 pilot (D-PILOT).

## 8. Evidence and the escalation ladder

**Claim kinds × minimum evidence.** Evidence kinds: E1 original at the key's address; E2 identical copy or mirror
with proven identity; E3 local copy or excerpt with version and locator; E4 derivation from checked premises; E5
reproduction by code; E6 independent secondary accounts; E7 idea-only (posts, forums, video, AI text, reviewer
memory). **E7 never counts, alone or in any number.**

| Claim kind | Minimum | E6 (corroboration) allowed |
|---|---|---|
| definition, convention | E1–E3 with locator, scope; competing conventions named | yes, for stable common usage |
| formula, method, theorem | E1–E3 (key + equation/section) or E4 with E1–E3 premises | no |
| numeric result, computed | E5 (generator, inputs, tolerance) or E4 | no |
| numeric result, third-party | E1–E3 with observation id, or E5 over pinned data | no; else labelled "per <source>" |
| product or library behaviour | E1–E3 official docs or `git:` at a version | no |
| practice observation | one first-hand source passing the four tests (independent, first-hand, dated, scoped) | yes, as the alternative |
| prevalence or comparison | population, method, independent confirmation | no |
| historical, attribution | E1–E3 | only for "commonly attributed to" |
| author's inference | checkable reasoning, labelled; premises meet their own rows | n/a |

The claim-kind table and authority classes are contract data with these defaults; a theme may tighten them.

**The claim inventory** (D-CLAIMS) makes the gate enumerable. The skeleton (`[plan]` of `README.toml`, §17) carries a TOML block of
`[[claim]]` entries: `id` (ASCII), `kind`, `outcome_required`, `planned_evidence` (E1–E6), `time_sensitive`, `section`
(a rubric marker id), optional `depends_on` (claim ids), optional `sources` (the keys it rests on; ADR 0002 D06)
and, for a claim planned at E5, `execution` (the id of its `[[execution]]` record in the same block). The article
binds a citation to its claim with an ASCII marker next to it, `<!-- azvedi:claim <id> -->`. `check` fails an
article marker with no inventory entry, an
outcome-required claim with no marker, and a duplicate id. The reviewer confirms the inventory complete for the
outcome; a missing claim is a finding. Kind, `outcome_required` and `time_sensitive` are read from the inventory,
never from a report row.

**Numbered citations** (D-CITE-FORM). A statement taken from a source carries the source's number and the place in it,
`[1, §12.2.4]`; the part marked `sources` lists the sources from 1, each entry with its key. A statement with no number is
the author's own: a derivation, a calculation or an explanation. `check` fails a number with no entry, an entry nothing refers
to, a list whose numbers are not 1, 2, 3 …, and a claim whose text does not refer to the `sources` its inventory
entry names. The tool sees that a reference is there; whether the place supports the statement, and whether an
unnumbered one was taken from somewhere, the reviewer judges. An older article without a numbered list gets one note until
its next rework (D-CITE-OLD). The title of an entry links the source's address; a copy on this machine is found by the key and never
written into the article (D-LINK-WEB, D-LINK-LOCAL).

**Escalation ladder when the original is unavailable.** Each accepted key claim records the rung it rests on.

| Rung | When | Recorded | Checked by | Stamp binds |
|---|---|---|---|---|
| R0 original | the key's address serves the content | key, version (edition, arXiv vN, commit, `retrieved` for web), locator, sha256 of the fetched copy | tool resolves id; reviewer judges support | `key@version#sha256` |
| R1 mirror | original closed, bot-filtered or dead | manifest row `origin=mirror`, different host, original's availability, sha256, `identity` (what matched: DOI/arXiv id in file, ISBN+edition, page span, known hash) | tool: manifest rules; reviewer: identity matches cited version | `key@version#sha256` |
| R2 local | private corpus or registered copy | registry commit, path, sha256, variant; excerpts ≤ 2 lines in records | tool: entry exists, sha256 matches; on a machine without the corpus the key is *skipped* and cannot count as opened | registry commit + sha256 |
| R3 derived / reproduced | no inspectable source but checkable premises or code | derivation with premise keys, or the `computed_by` record and command | tool reruns E5 in the sandbox within tolerance; reviewer checks E4 logic and never treats a rerun as independent confirmation | premise ids + generator/input digests |
| R4 corroborated | claim kind allows E6 | ≥ N independent lines (contract, default 2); each line: key, version/retrieved, `line` group id, first-hand, conditions; copies of one source share a line id | tool: distinct line ids ≥ N and kind allowed; reviewer: independence and agreement on idea *and* conditions | one `key@version#sha256` per line |
| R5 narrowed / open | nothing above holds | narrowed wording, question moved out of reviewed material, or an open finding; article carries `label.unresolved` | stamp gate refuses an open outcome-required claim | nothing |

Bound ids carry the full sha256; `sha8` is for display only. Any change of a bound id (new version, sha mismatch,
registry commit, generator or input digest) reopens the claim as `evidence-changed` at the same text digest.

**Freshness** (D-FRESHNESS). The contract declares a refresh cadence per key scheme (`[evidence.refresh]`, days). A
claim marked `time_sensitive` needs a declared cadence for its keys, or `check` fails. `azvedi sources refresh`
refetches: a changed sha256 derives `evidence-changed`, and an elapsed cadence without a refresh derives
`evidence-stale`, which a `--verified-only` plan does not count as verified. An `evidence` review (§7) clears either.

**Reproduction sandbox.** Each claim planned at E5 names an execution record, `[[plan.execution]]` in the unit's `README.toml`
(command, inputs, the outputs it produces, a tolerance per output value — absolute or relative —, timeout,
environment, network policy); one record may serve several claims. The E5 rerun executes the command in a temporary
directory holding copies of the declared inputs, with a timeout, an environment cleared except declared variables, and
the declared network policy recorded (azvedi cannot enforce it). The record — execution id, command, input digests,
exit status, output digest, each output value against its tolerance — goes into the review run and is the execution
of record for the gate. An E5 claim without an `execution` id, or naming an undeclared one, fails `check`. The
record states each number as the article gives it (`label`, `value`, `tolerance`), so a rerun compares the output with
the text. A result derived in the text (E4) needs no run.

**Where it is recorded (one owner per fact).** *Article:* the citation next to the claim — key, address, human
locator and version in the material language, plus a label only below R2 or where the evidence kind needs one; the
copy path is derived from the key. *Review report:* the sources-checked table
`claim_id | key | version | locator | rung | sha256 | line | access(card|span|full) | outcome(supports|contradicts|partial|not-opened) | online_checked`
(`access` derived from the spans the driver served, §7; minimum per D-CARDS). *Consumer
manifest:* `key, origin, url, source, availability, path, sha256, bytes, retrieved, via, identity, version`. A separate
claim register stays optional (D-PILOT).

**Offline review is acceptable exactly when** (D-OFFLINE): every outcome-required claim has a row at R0–R4 whose
evidence the driver served from local copies; the driver re-verified every local file's sha256 when it built the pack
(recorded in the run); each R1/R2 copy's identity was established earlier (networked fetch, register record or
registry pin); every time-sensitive claim's evidence is within its refresh cadence; every computed claim has a passing
E5 rerun record; the run is not contaminated. R4 on `web:` keys still needs its online check (D-CORROBORATE).
`network` becomes informational.

**Address status** is one of `open|closed|bot-filtered|dead|unknown`; HTTP 401/403/429 map to `bot-filtered`, only a
resolver 404 maps to `dead`. A missing original is a fact about the address, never a description of what an agent
failed to do.

## 9. Graph — minimal v1

The graph is a **pure projection** of declarations, built in memory by `plan`, `check` and `reader` in milliseconds;
nothing is committed (D-GRAPH-STATE). v1 node and edge kinds:

- `unit` (one per discovered unit, id from §5), `gap` (a declared prerequisite that resolves to no unit — a known
  missing unit).
- `requires` (hard or soft; optionally conditional on a goal, role or branch). A hard cycle is an error for the
  plans that touch it; soft edges break ties only.

**Three strengths of a prerequisite** (D-PLAN-LINKS, D-PREREQ-FORM):

| Strength | Written as | Adds the unit | Orders | In a circle |
|---|---|---|---|---|
| `required` | `[plan].prerequisites`, or an entry `[[plan.prerequisite]]` | yes | yes | an error of the plans that touch it |
| `text` | a link of the prerequisites part, where the unit has no `[plan]` | yes | yes | becomes a preference; the plan names the circle and places its units together, before what needs one of them |
| `helpful` | an entry with `need = "helpful"` | no | breaks ties | ignored |

```toml
[plan]
prerequisites = ["algebra/02_matrices"]   # required for everybody

[[plan.prerequisite]]
unit = "algebra/05_numbers"
need = "helpful"                          # or "required"
when = { role = "developer" }             # optional: goal, role, branch
```

**Three declaration states** stay distinct: an explicit empty declaration (the prerequisites marker with the
contract's `label.none` — the unit is known to need nothing), no declaration (*unknown*, reported as uncertainty), and
a declared prerequisite that resolves to no unit (`gap`).

**Conditional edges are filtered first.** A plan selects a track (§11); edges whose goal, role or branch condition
does not hold for it are dropped before the closure is built and before cycles are detected, so a cycle in another
branch never breaks this track.

**The dump is the review surface.** Since nothing is committed, `azvedi graph` prints a byte-stable dump (nodes and
edges sorted by id, one canonical line each, fields in a fixed order), so a relation change reads as a clean diff.

Every edge carries two separate fields: **`asserted_by`** (`human` | `model-proposed`) and **`extracted_by`**
(`parser` | `model-with-quote`). **Proposals do not order** (D-PROPOSALS): a `model-proposed` edge that no human has
acknowledged never enters closure, ordering or cycle detection; each plan report lists such edges in a `proposals`
section with the order change each would cause. A human-declared edge from an unstamped unit is flagged
`unreviewed-ordering` in every plan that uses it.

**After the pilot** (D-GRAPH-V1). None of the following gates a stamp in v1; each returns as a separate specification
delta only when the pilot shows it closes its defect at an acceptable upkeep. Order of priority:

1. `claim` nodes with `states`, `supported_by` and cross-unit `depends_on`, projected from the claim inventory (§8),
   and stamp-by-node-set — closes: the change-impact set is section-precise, not claim-precise; support coverage is
   counted by hand.
2. `term` nodes with `uses`/`defines` — closes: a unit uses a term no earlier unit in the plan's order defines. A
   vocabulary admission changes what checks recognise at an unchanged content digest; it re-runs mechanical checks,
   never content review, and extends the precedent of `digest-basis-changed` (§6) to check inputs.
3. `value` nodes with `computed_by` — closes: a stated number is not wired to its generator and tolerance
   (`evidence-changed` already detects a changed generator or input).
4. `outcome` nodes with `assesses` — closes: by-date infeasibility names files, not lost outcomes (until then the
   outline item's intended outcome is the proxy).
5. `variant_of` — closes: competing conventions revised apart.

Also deferred: a hub report (the most-required units) and revision adjacency (an overdue neighbour surfaced in the
same sitting), which need pilot data to be more than guesses; a reverse-path report of which tracks a change affects,
advisory only until a pilot shows it misses nothing a full review finds. Guardrails: no ontology ahead of evidence, no
graph store or query language, no embedding-derived edges, no `related` catch-all, model-written declarations
arrive on write or re-review and never in a bulk pass (a human acknowledgement may cover a list, recorded id by id,
§17), and the graph computes a blast radius but never decides editorial vs
substantive.

**The engine is azvedi's own** (D-GRAPH-ENGINE): a small graph on the standard library. `alatyr`, the owner's separate package for graphs of declared links,
may replace it later without a change of any declaration.

## 10. Similarity and the decision module

Some recurring questions are closed choices that a model can *propose* well and a human or reviewer *accepts*:

| Point (proposal) | Input | Output | Accepted by |
|---|---|---|---|
| `placement` — where does a captured idea belong | draft text vs unit corpus | ranked units/sections, or "new unit" | author |
| `duplicate` — does a new unit overlap an existing outcome | unit outcome + text | overlapping units with scores | author |
| `prerequisite` — candidate `requires` edges | unit text vs outcomes of other units | ranked edges, `asserted_by=model-proposed` | human (acknowledge) |
| `change-class` — editorial or substantive | diff + context | class + confidence | independent reviewer (D-EDITORIAL) |
| `synonym` — candidate term aliases (post-pilot) | term mentions | alias pairs | vocabulary owner |

**Boundary.** Proposals never stamp, never change a status, never order a plan, and never count as evidence. The core
ships a **similarity port** with a stdlib lexical default (BM25 over unit text); embedding similarity and learned
deciders come from an **external decision module** reached through an adapter — a process adapter (JSON ask on stdin,
answer on stdout) or a library adapter — configured in the consumer's contract. azvedi declares its points as data
and feeds labelled outcomes (the human's or reviewer's acceptance) back to the module. The module is `veta`, a separate
package (ADR 0003 D03 names it by its earlier design name in akmon, `metis`): `ask`/`answer`/`outcome` messages, points
as config, deciders promoted only by a statistical test on held-out labels. Its answering core and adapters are built,
its learning cycle is not. azvedi depends on its message schema, never on akmon (D-DECISION).

**Embeddings save input, not judgement.** An embedding score is model-versioned and not tool-verifiable, so it is
never a `tool`-level fact (§16). Through the external adapter it may rank candidates for retrieval points —
source-search prefiltering, coverage mapping candidates (§17), `placement`, `duplicate`, `prerequisite`, and clustering
of near-duplicate cards — always as proposals, with exact and lexical checks still deciding keys, quotes, formulas and
numbers. It never decides support or sufficiency, a rung, a review verdict, scope acceptance, contamination or
independence, plan order or dates, or any status. An adapter that offers it records the model and its revision, keeps
a content-addressed index invalidated by unit and source digests, works from an offline snapshot, never touches a
digest or a stamp, and reports a quality check per material language. azvedi records the model and revision named in
every answer next to the proposal and refuses an answer that names none. M0 runs without it: the pilot first measures
BM25 recall and pack spend on the reference, and the adapter is added only where source-search or coverage recall is
the measured bottleneck.

## 11. Plans and the learner

Plans are produced by code only: pure functions of (graph, statuses, learner state, contract, explicit planning
date). An LLM may propose inputs (§10) that a human accepts; it never chooses order or dates.

**Tracks** (D-TRACKS). A plan is computed for a track declared in the contract, `[plan.tracks.<id>]`: the goal, the
role or branch conditions that select conditional edges (§9), the targets (unit ids or accepted outline item ids),
outcome priorities, and an optional route — an ordered list of unit or outline item ids that only breaks ties. The
command line selects `--track`, or `--outcome` for an ad-hoc track with the default goal; the contract names a
default track. Without a route the route step of the tie-break is skipped. Only accepted outline items (§17) become
`gap` nodes; unaccepted items appear in the author plan as proposals.

An entry of `targets` and `route` is a unit id or a folder that stands for every unit under it; one that holds no unit is a gap; without targets or tracks
the plan covers every unit (D-TRACK-FORM):

```toml
[plan]
default_track = "developer"

[plan.tracks.developer]
role = "developer"
targets = ["algebra/03_systems"]
route = ["algebra/01_numbers", "calculus/02_limits"]
```

A unit that a routed unit needs takes the place of the earliest unit that needs it, so the route is not held back by what it did not name.

**Every plan explains itself.** For each step it lists the targets that require it. A target that cannot be reached is
reported with its blocking dependency path — a `gap`, a hard cycle, or a prerequisite excluded by `--verified-only`
— together with what resolving each blocker would make available, and the unaffected targets are still scheduled.
Unacknowledged proposals are listed apart (§9).

- **study** — closure of active hard prerequisites of the selected outcomes, topological order, stable tie-break
  chain: hard order → soft edges → route preference → status preference (only inside the eligible set, when
  enabled) → unit id. Drafts are included and shown as drafts by default; `--verified-only` is an explicit policy.
  Unknown prerequisite coverage is reported as uncertainty.
- **revision** — the ladder (contract, default `[3,7,14,30,60,120]` days) over learner outcomes.
- **by-date** — one weekly budget across first study (including self-check and companions), due revision and
  goal-specific practice; a prerequisite shared by several targets is counted once. The feasibility report measures
  the longest chain of hard prerequisites in weeks — its summed declared effort at the weekly budget, units of unknown
  effort reported as such — and a target whose chain exceeds the weeks remaining is infeasible whatever the rest of
  the budget. If it cannot fit, return a prerequisite-closed partial plan by declared outcome priority,
  with uncovered outcomes and reasons (missing material, insufficient hours, a chain that is too long); unknown effort is listed apart. Hours left over
  begin the next target that does not fit (D-BYDATE-REST). Rebuild from current
  progress when the learner falls behind.
- **author** — missing or unverified units blocking the selected outcomes, ranked by the outcomes they unblock;
  learner time and authoring effort stay separate.

**Learner state** (schema owned by the package, one file owned by the consumer, written by its reader, only read by the commands of azvedi, D-LEARNER-STATE, D-PROGRESS-PLACE; `[plan].learner_state` gives its path): per unit `status`, `box`, `at`, `due`,
and per attempt `{task, result: completed|needs-repeat|not-attempted, at, digest}`. An outcome counts as
**demonstrated** when the learner records a completed attempt of the unit's self-check or of a task in its goal
practice part (`marker.practice`, §5) whose `digest` is the unit's current digest or reaches it only through
editorial restamps; attempts without a digest stay as history and do not count; material trust (`verified`) and
learner readiness (`demonstrated`) are never merged.

**Effort** is declared in the unit's skeleton (`effort_minutes`, optional, §17), else taken from the contract's
`[plan.effort].study`; with neither it is unknown, reported and never guessed. One revision takes
`[plan.effort].revision`. The by-date practice line counts the units of the track that carry a goal practice part.

## 12. Reader and charts (extras)

The reader shows the unit tree, articles with companions under one entry, statuses, the ladder and plans; its UI
strings come from catalogues (§4). It uses `plan/` for the ladder and order. Porting requires rewriting reference
syntax to the package floor (PEP 758 `except` forms), declaring `pydantic`, and an offline-capable asset policy for
vendored JavaScript. Charts provide the page style, sliders, PNG export, gallery and screenshot as generic
machinery; topic generators stay in the consumer. Both extras move **last**, after the core is in use (D-EXTRAS-ORDER). The reader
moves now, before the first release, in the five steps of D-READER-PORT; charts wait. Until the last step a consumer's own reader takes the unit list, the
derived states, the stamps and the files of a unit from `azvedi status --json` (spec R39) and derives none of them itself.

## 13. Measurements

Measurement is evidence for the method's own choices (pilot, defaults), not a gate.

- **Authoring cost:** per work level and kind (§16) — input, cached input, output tokens, available cost, wall time,
  owner time; blocked and rejected attempts counted; cost per accepted unit; share of worker outputs the tool
  rejected; escalations by trigger. Harness-specific log readers are adapters (Claude Code is one); the
  record format is harness-neutral.
- **Review yield:** findings by type and severity, missed key defects in the pilot, time to acceptance, rework scope.
- **Evidence coverage:** keys by scheme, rung distribution, authority tiers, malformed keys, bare URLs.
- **Learner:** attempts, demonstrated outcomes, revision adherence, plan slippage.
All outputs go to the consumer's measurements folder; the package ships the collectors and the formats.

## 14. Attachment

One console program `azvedi`; extras add `reader` and `charts`. What each verb may write:

| Verb | Writes |
|---|---|
| `init` | `study.toml` and `CLAUDE.md` only if absent, the block in `AGENTS.md`, harness wrappers, the record |
| `sync` | the block in `AGENTS.md`, harness wrappers, the record |
| `sync --check`, `verify`, `check`, `graph` | nothing |
| `update [--ref]` | what `init` writes; never `study.toml`; prints pending contract migrations |
| `migrate [--apply]` | nothing; `--apply` writes the migrated `study.toml` |
| `status [--independence]` | nothing; `--update-tables` rewrites only generated blocks |
| `review` | a run directory (§7) |
| `stamp`, `restamp [--editorial\|--basis]` | the review file beside the article (§6), the status line |
| `sources [refresh]` | the source cache and manifest |
| `cards` | the card store (verifies quote and TOC cards) |
| `pack <kind> <unit>` | a work pack (§16) to stdout or `--out`; `pack span`, `pack attempt` and `pack reveal` log to the run directory (§7) |
| `engines` | nothing; prints each engine's capabilities and reachable independence (§7) |
| `coverage <theme> [--accept [--ack-edges …] [--ack-memory …]]` | the coverage report; `--accept` writes the acceptance record (§17) |
| `plan` | plan outputs |
| `metrics` | the measurements folder |

Mount modes `package` (a version tag) and `path` (migration); `vendored` on demand. `sync` keeps a short block
in the consumer's `AGENTS.md`, a table "work → what to open" (ADR 0005 D12), and harness wrappers generated per harness from templates (one generator per
supported harness — neutrality means no tool *requires* a harness, not that none is known). The method is not copied: agents open it in the folder
`azvedi path method` prints. On a fresh checkout CI runs `azvedi sync && azvedi sync --check`.
A skill has one source, `skills/<name>/SKILL.md` in the root of this
repository, and a stub per provider in the consumer (ADR 0005 D08). Skills shipped: `scope` (theme outline and unit skeleton, §17), `author`, `verify`, `review`, `plan`, `capture`
(draft capture into a holding pen — a folder the contract declares outside unit discovery, so a captured draft is
never a unit — with a placement proposal, §10).

## 15. Applying it to the reference project

What changes for `exam_preparing`. The first path reaches the first stamps at the coarsest scale that can stamp —
one engine, the `full` mode, no budgets and no coverage command — then refines to the change modes, budgets, coverage
and one plan, which close M0 (D-M0-SLICE). The practical v1 outcome is a handful of `verified` units inside a corpus
that stays mostly `draft` (plans include drafts by default): every stamp needs re-authoring to the rubric, a claim
inventory, cards and an independent pass, and the pilot costs that path per unit before the corpus is planned.

1. **Baseline.** Freeze golden fixtures from the reference: per-unit `rev`, `status` output, `roadmap --dump`,
   `check_sources --check`, link check. Convert tests that assert on live content into fixture tests. The exact
   fixtures and owner-run parity evidence stay in the reference; the package's own tests use synthetic fixtures.
2. **Contract.** Express its layouts, Russian markers and status words, engine ladder and ladder in `study.toml`.
   **Parity** is defined on an unchanged fixture: outputs equal the baseline except the digest generation and the
   listed intentional deltas (status output gains the derived ids; a route cycle is reported instead of silently
   dropping predecessors).
3. **Core in use.** Its scripts become shims over azvedi (mount mode `path`); statuses stay draft; the new digest is
   adopted before the first stamp. Sources, cards, the evidence gate, checks, the skeleton pack, and the review driver
   in the `full` and `pre-check` modes with run records, one engine adapter, the E5 sandbox and the spend block are in
   place. A pilot unit whose theme has no accepted outline carries a skeleton with no outline item id.
4. **First stamps** — the pilot (D-PILOT). Its run record is defined first: per unit the goal, the engines per level,
   the review configuration (independence, passes), findings, spend by level and kind, wall and owner time, and a
   defect list adjudicated independently of the reviewers being compared; configurations are compared on the same
   frozen inputs. One unit per goal the reference supports is re-authored to the rubric, reviewed and stamped. First
   stamps are tested on deliberately edited fixtures, separately from parity. Until step 5 a stamped unit that
   changes is re-reviewed in the `full` mode.
5. **Refinement.** The `change`, `evidence`, `editorial` and `upgrade` modes with snapshots and the impact set;
   budgets with reservation and escalation, their numbers taken from the spend the first stamps recorded; the outline
   packs, the basis-mapping coverage and outline acceptance (§17).
6. **Plans.** The study and author plans replace `roadmap.py` ordering for one role's track; the computed order is
   compared with the frozen curated route and every difference is explained (an edge, a tie-break or a missing
   declaration). Steps 5 and 6 close M0.
7. **After M0:** the by-date plan with learner readiness, attachment and wrappers,
   measurement adapters, the similarity port and decision adapter (with similarity-assisted coverage mapping), the
   method split, the extras, the pin and shim removal — as in the plan.

The reference's in-flight seven-stage pilot is concluded with a recorded decision and then superseded by § 7's
proportional review (D-PILOT); the two methods must not run in parallel.

## 16. Token economy — a verifier orchestrates, workers execute

Generating and reading text with a strong model is the method's dominant running cost: once sources are included, a
review pack is many times the size of the article it reviews. Economy is therefore part of the method from v1, not a
later optimisation: **every step runs at the cheapest level whose output can be checked, and the strong model spends
tokens only on judgement.** The method names levels and kinds of work; the consumer's contract maps each level to an
engine and model (§5), so no model name enters the method. What an authoring session must do is in the method text
`delegate.md`, which the skills name before their first step.

| Level | Who | Spends | Does |
|---|---|---|---|
| `tool` | azvedi code | no tokens | everything decidable: digest, status, key grammar, address status, sha256 and identity, links, labels, presence of rubric sections, claim inventory, quote match and card context, E5 rerun, the corpus brief, pack assembly, applying approved hunks, budgets |
| `worker` | an economical model | input-heavy, short output | mechanical reading and search: find candidate sources and mirrors for a claim, read cached sources and return quote cards, write extractive authoring briefs, write editorial hunks, format |
| `author` | a mid-level model | output, once | writes the article from the skeleton and accepted cards; writes the hunks for substantive findings |
| `verifier` | a strong model | few, high-value tokens | orchestrates: decomposes and routes the work, accepts or rejects worker output, chooses the evidence rung or narrows (R5), triages. writes the theme outline and the unit skeleton as separate tasks (§17). The **independent reviewer** (§7) is a verifier-level pass, by another model family or, when none is available, by the same family in a clean context |

**Kinds of work** and their starting level: `source-search`, `quote-card`, `toc-card`, `brief`,
`apply-hunk-editorial` at `worker`; `draft`, `apply-hunk-substantive` at `author`; `orchestrate`, `outline`, `skeleton`,
`review` at `verifier`. A contract without
a `worker` engine runs worker kinds on the `author` engine, and `check` warns that the economy is degraded.

**Rules.**

1. **Tools before tokens.** A model never does what a tool can decide. `check` is green before any review pass; a
   pre-check model pass sees only what the tools cannot decide.
2. **Workers return facts a tool can verify, never judgements.** The tool checks each kind mechanically:
   `quote-card` and `toc-card` — exactly one normalised occurrence in the locator's window of the cached copy;
   `source-search` — the key is well formed and its address status is known; `brief` — every item cites a unit or
   claim id and a tool-verified span, and a brief is advisory, never a source of scope or evidence; a hunk — it applies
   to its declared span only, and the tool, not a model, applies an approved hunk. The corpus brief that outline and
   skeleton packs carry is assembled by the tool from unit ids, declared outcomes and digests, with no model. Support, sufficiency, correctness and the rung are decided at the verifier level. A weak worker can
   be wrong cheaply; it cannot make a claim pass.
3. **The verifier reads packs, not corpora.** The tool builds every pack to a declared budget: for a review, the
   prompt pack of §7; for orchestration, the brief, the cards and the tool results. The full text of a source is opened
   only when the verifier asks the tool for a named locator. The sources-checked table (§8) carries an `access` column
   (`card|span|full`) derived from the spans the driver served, so the run shows what the reviewer actually read
   (D-CARDS).
4. **Escalate on signal, one level at a time.** Work starts at the cheapest adequate level and moves up only on a
   signal: a tool verification failed twice, a worker flags uncertainty or returns nothing, the verifier rejects a card
   or asks for a span it cannot get from the tool (a span read through the tool is not an escalation). Retries are
   counted per work item; escalation ends at `verifier`, and a second verifier failure stops the run with a report.
   The source ladder works the same way: searching for R1 mirrors, R2 copies and R4 independent
   lines is worker work, proving identity is tool work, accepting a rung or narrowing to R5 is verifier work.
5. **Pay once, reuse by content id.** Cards are cached by `key@version#sha256` plus the claim digest; unit briefs by
   the unit digest; runs while the digest holds; source copies by sha256. An unchanged digest is re-reviewed only in
   the `upgrade` and `evidence` modes (§7). A change review receives the tool-computed hunks, the impact set and the
   previous findings and dispositions extracted verbatim by the tool. `evidence-changed` and `evidence-stale` reopen
   only the cards of the affected claims.
6. **Short outputs at the top.** The verifier returns findings and patch hunks, never a rewritten article; findings
   are capped (§7). The author writes the hunks for substantive findings and a worker those for editorial ones; the tool
   applies an approved hunk exactly. Hunks are computed and written over the canonical content of §6, block by block;
   the canonicaliser keeps a map from each canonical block to the raw line range it came from, the tool replaces that
   raw range, and the application succeeds only when the resulting digest equals the hunk's declared target digest.
7. **Cache-stable packs.** Every pack puts its stable parts first, in a fixed order (method, checklist, contract rules,
   theme rules), and the unit-specific parts last, so an engine with prompt caching reuses the prefix across units.
   Assembly is deterministic.
8. **Budgets stop; they never overrun silently.** The contract may declare a token budget per kind of work, per unit
   and per run. Before every call — delegated and parallel ones included — the driver reserves the estimated input
   plus a capped output allowance against every declared cap and refuses the call if the reservation does not fit;
   after the call it reconciles with the provider's usage, and records the reservation as spend when the engine reports
   none. Spend is recorded by level and kind (§13). A refused call stops the run with a report; the owner raises the
   budget or narrows the task. The package ships no default numbers until the M0 pilot has
   measured them.
9. **Batch where the engine supports it.** Worker kinds that run over many sources or units (cards, briefs) may use an
   engine's batch mode, declared in the contract; nothing requires it.

**Quote card** (`sources/`): the worker returns only `claim_id, key, version, locator, quote` (at most two lines, the
excerpt limit of §8). The tool resolves the locator to a bounded window of the cached copy (the named section, or ±N
lines; contract, default 20), requires exactly one normalised occurrence of the quote in it, and adds the span offsets,
the context on each side (contract, default 3 lines) and the copy's sha256 itself; the card names its worker. A card
whose quote is missing or ambiguous is rejected at no model cost. The checklist tells the reviewer to ask for a span
whenever the card cannot show the claim's conditions.
A card is evidence *material*, not acceptance: the `outcome` of a sources-checked row is always the reviewer's. Cards
are consumer state, stored next to the source cache.

**Independence under delegation.** The cards that the author's side commissioned reach the reviewer as tool-verified
text only, without the worker's opinion. The pack lists every cited key and every outcome-required claim *without* a
card, so a missing card becomes a finding rather than a silent gap. The reviewer may commission its own worker cards for
any claim, so the author's choice of quotes never bounds the review.

**One unit, end to end.**

0. Once per theme, before its units: the **theme outline** (§17). `worker` collects TOC cards and `tool` assembles
   the corpus brief; `verifier` runs two outline passes as separate tasks; `tool` runs the coverage check; the owner
   accepts (`coverage --accept`).
1. `verifier` (a separate task, §17): the **unit skeleton** with its claim inventory, built from the accepted outline
   item, its TOC cards and the corpus brief. The orchestrator accepts it.
2. `worker`: candidate sources for each planned key claim of the skeleton. `tool`: grammar, address status, manifest, fetch to cache,
   identity of mirrors and copies.
3. `worker`: quote cards from the cached copies. `tool`: quote match.
4. `verifier` (orchestrator): accepts the card set and the rung per claim, or escalates or narrows. Short output.
5. `author`: fills the skeleton from the accepted cards; a dropped section or planned claim needs a recorded reason.
6. `tool`: `check`.
7. `verifier` (independent reviewer, §7 order of independence): pack per rule 3, including the skeleton; findings
   and hunks.
8. `author` / `worker`: write hunks by class. `tool`: applies the approved hunks, digest, then a `change` review if
   needed.
9. `tool`: stamp gate.

In a harness with subagents, the `scope`, `author`, `verify` and `review` skills (§14) run these steps as delegated
subtasks. In a plain shell, `azvedi pack <kind> <unit>` emits a pack and `azvedi cards verify` checks the results; a
stamp-eligible review still runs through the driver and an engine adapter (§7), which is itself a plain process, so no
harness is required. Either way the levels, packs and verifications are the package's, and the choice of engines
belongs to the consumer.

## 17. Scope — theme outline and unit skeleton

Built so far (D-COURSE-SCOPE): the skill `azvedi-course` with `method/course.md` and `briefs/course-list.md`; the plan of a course is a page of the project. The commands and
`outline.toml` below are not built.

Coverage is decided before any text is written. What a theme includes and what a unit must say bound everything
downstream: the author fills the skeleton, the reviewer checks against it, and the author plan counts its gaps. A
topic nobody planned is invisible later, because no check fails on it. Scope is therefore a **separate strong-model
task with a task statement owned by the package**, not a by-product of drafting.

| Artifact | Covers | Contents | Where | Accepted by |
|---|---|---|---|---|
| theme outline | a theme or section | items (concepts, methods, conditions and limits, competing conventions, common errors, applications, goal practice), each with an id, intended outcome, depth per goal, proposed prerequisites and `basis`; an `out-of-scope` list with reasons; an `unsure` list | `outline.toml` at the theme root (path declared in the contract; ASCII keys, surface text in the material language) | the owner (D-OUTLINE-ACCEPT) |
| unit skeleton | one unit | outcome, prerequisites, the rubric's sections, the claim inventory (§8), the example to build, the self-check task for the goal and any goal practice tasks, `effort_minutes` (optional), exclusions, the outline item id and outline digest it was cut from (none only while the theme has no accepted outline; once it has one, `check` fails a skeleton without an id) | `[plan]` of the unit's `README.toml` ([0001 D11](../adr/0001-trust-loop.md#d11)) | the orchestrator |

**A separate task in a clean context.** The orchestrator launches each outline or skeleton pass in a fresh context.
`azvedi pack outline <theme>` and `azvedi pack skeleton <unit>` assemble the pack:

- the package's **task preamble** (`method/briefs/outline.md`, `skeleton.md`);
- the goal and the learner profile from the contract;
- the tool-assembled brief of the existing corpus, so the pass neither duplicates nor contradicts it;
- the coverage material;
- the theme's notes from the contract, which only add to the preamble.

The orchestrator's own context (routing, worker outputs, earlier drafts) never enters, so it cannot narrow the scope.
Each pass is a driver run like a review (§7): its `run.toml` records the session id, the pack digest and the engine,
so a clean context is shown by the record, not assumed from the pack.

**The task preamble** is owned by the package, written in English and versioned with the method (ADR 0001 D03). It
asks the model to:

1. State the coverage axes of the goal before listing items:
   - learn: the conceptual dependencies;
   - exam: the syllabus objectives and their weights;
   - interview: typical questions and the follow-ups that change one assumption;
   - field-entry: the practitioner's tasks.
2. Enumerate items from its own knowledge first, then reconcile them with every coverage source. For each item, record
   its `basis`: `source:<key>#<locator>` for every source that lists the item, or `memory`.
3. Make conditions, limits, competing conventions and common errors items in their own right, not afterthoughts.
4. List what is deliberately out of scope and why, and what it is unsure of.
5. Give the depth per goal and propose prerequisites; they enter the graph as `model-proposed` (§9).
6. Write surface text in the material language and ids in ASCII, and return the fixed schema only.

**Coverage material is not evidence.** Workers collect coverage sources — syllabi, exam objectives, tables of
contents and indices of standard texts, curricula, the consumer's route files — and return **TOC cards** (`key,
version, locator, entry, sha256`). The tool verifies a TOC card like a quote card (§16). A coverage source says what
belongs to a subject, not that a claim is true. Model memory is a legitimate basis for *scope* and never for
*evidence*: E7 stays E7 (§8).

**Coverage is a chain of checked links:**

```text
source entry → outline item → skeleton claim → article claim → evidence
 (TOC card)     (basis)        (claim id)       (claim marker)  (row, bound id)
```

Every link already exists as data and is checked without a graph: `basis` by the coverage check, the outline item id
in the skeleton by `check` (an id the accepted outline does not contain fails; the ids also give the outline → unit
map mechanically, with no similarity), the claim
markers against the inventory by `check` (§8), and the rows and bound ids by the stamp gate (§6). Walked backwards,
the same chain is the change-impact path of a source change. Whether the cited sections deliver the outcome at the
depth the goal needs stays the reviewer's judgement (a coverage finding).

**Coverage check** (`azvedi coverage <theme>`). Each run freezes its coverage inventory: every TOC-card entry with a
stable entry id, and the sections a worker could not access listed as `unchecked`. The mapping is mechanical first:
an entry is covered when an item's `basis` cites its source and locator. After M0, the similarity port (§10) proposes
mappings for the entries no item cites, and the verifier confirms them; a lexical score is never a mapping by itself.
The report lists:

- **coverage gaps:** entries mapped to no item and absent from `out-of-scope`;
- **unchecked:** entries and sections not inspected, reported apart from gaps;
- **memory-only items:** items with no `source:` basis. A worker searches for a coverage source; "none found" is not
  proof of absence, so such an item stays only with the owner's acknowledgement in the acceptance record. With no TOC
  cards at all, every item is memory-only and the report says so;
- **disagreements** between the two outline passes;
- **delivery:** accepted items with no unit (unbuilt, `gap` nodes), items whose units are drafts or await review,
  and items whose units' latest run says `coverage_confirmed`; mappings made under another outline
  digest are reported stale even when the unit files are unchanged.

**A second, independent outline pass** (D-OUTLINE-DUAL). A theme outline is short and has the most leverage, so it
gets a second pass in its own fresh context, by another model family where one is available and otherwise the same
family, in the order of §7. The tool matches items of the two passes first by a shared `basis` entry, then by
similarity proposals the verifier confirms (until the similarity port lands after M0, by shared `basis` only); ids
are assigned after the merge, and unmatched items are listed as disagreements for the owner. A unit skeleton gets one
pass.

**Acceptance** (D-OUTLINE-ACCEPT). The owner reads the coverage report and runs `azvedi coverage <theme> --accept`,
which writes a tool-written acceptance record next to the outline: the outline digest, the coverage-report digest
and the memory-only items acknowledged with `--ack-memory all|<ids>`. Accepting the outline accepts its items, not its
prerequisite edges; edges are acknowledged separately (`--ack-edges all|<ids>`) and otherwise stay `model-proposed`.
`all` is expanded at acceptance: the record lists every acknowledged item and edge by id, so the acknowledgement is
reviewable line by line. A changed outline digest
voids the acceptance. `check` flags a skeleton cut from another outline digest as `outline-changed` (informational).

**Downstream.**

- Accepted outline items that have no unit become `gap` nodes (§9), and the author plan (§11) ranks them;
  unaccepted items appear there only as proposals.
- Outline prerequisites become `requires` edges with `asserted_by = model-proposed` until a human acknowledges them;
  until then they order nothing (§9).
- The author fills the skeleton; dropping a planned section or key claim needs a recorded reason in the brief.
- The independent reviewer checks the article against the skeleton, and the skeleton against the unit's outcome. A
  missing item the outcome needs is a **coverage finding**.

## Grounds

- **Tool-only stamp bound to a digest.** Rejected: human-set status (drifts silently), per-file timestamps (no content
  binding).
- **Adopt digest v1 before the first stamp.** Rejected: dual legacy/new digests (complexity protecting zero documents).
- **Graph in memory, minimal kinds.** Rejected: committed artifact (pre-commit rewrites tracked files, adds a staleness
  axis); full ontology now (freezes a process the pilot has not tested).
- **Separate `asserted_by` from `extracted_by`.** Rejected: one `origin` field (rejects parser-read human edges, lets
  agent-written drafts order plans).
- **Corroboration by class and count, never by idea-only sources.** Rejected: the reference's flat ban (blocks stable
  definitions with no single canonical source); azvedi's earlier unrestricted agreement rule (not checkable).
- **Offline review by per-claim access.** Rejected: blanket `network: yes` (does not prove sources were opened; blocks
  valid local evidence).
- **Similarity as proposals behind a port; embeddings external.** Rejected: embeddings in core (breaks stdlib core);
  model-decided order or status (breaks plans-by-code and tool-only stamp).
- **Language-neutral parsing.** Rejected: localised regexes in tools (the reference's Russian status regex sits inside
  its hash path).
- **Levels of work with tool-verified worker output (§16).** Rejected: one strong model end to end (the cost is
  dominated by input that a cheap reader could condense); a cheap model judging support (trust that cannot be
  checked); the reviewer reading every full source for every claim (cost with no added check over a verified quote
  and its context, D-CARDS).

- **Scope as a separate strong-model task with a package preamble (§17).** Rejected: scope as a by-product of
  drafting (a mid-level author decides coverage, so its gaps stay invisible); scope from memory alone (completeness
  cannot be checked); scope from one source's table of contents (inherits that source's omissions).
- **Same-family clean-context review as the fallback (§7).** Rejected: no stamp without a second family (blocks a
  single-vendor consumer); same-family review inside the author's context (not independent).
- **A driver-written run and one stamp predicate (§6, §7).** Rejected: a model-written report with a self-reported
  header (a mistaken or fabricated header stamps); a gate that checks only the presence of rows and dispositions (a
  `partial` row or a deferred blocking finding stamps).
- **A machine claim inventory (§8).** Rejected: claims found in the prose by the reviewer (the gate cannot enumerate
  them and fails open); a mandatory separate claim register (duplicates the skeleton).
- **Review modes with a tool-computed impact set (§7).** Rejected: never re-reviewing a stamped digest (blocks the
  independence upgrade and evidence-only review); hunk-only review (an edited premise invalidates unchanged
  dependents); a full review per edit (cost).
- **Plans per declared track (§11).** Rejected: selected outcomes alone (nothing selects the role or branch of a
  conditional edge, so a cycle or gap in another branch blocks the plan); a route as the selector (a route is a
  preference, not a scope).
- **Proposals never order a plan (§9).** Rejected: unacknowledged edges in the order with a flag (a model would
  change the order); dropping them silently (a likely prerequisite disappears without a sign).
- **An engine adapter with declared, shown capabilities (§7).** Rejected: trusting the harness to isolate (four gate
  conditions would rest on an undefined interface); one supported harness (breaks harness neutrality).
- **Answers out of the review copy (§7).** Rejected: withholding the answer only from the pack (the file is still
  readable in the copy, and the attempt-before-reveal condition rests on the model's word).
- **First stamps before refinement (§15).** Rejected: every review mode, budgets and coverage before the first stamp
  (surface no stamp has exercised; budgets without measured numbers).
- **Not accepted from the external reviews:** hashing raw bytes only. Prose normalisation stays, so a rewrap is not a
  substantive change; the concrete holes that finding named (trailing whitespace in code, hard breaks, inline code,
  byte framing) are closed by the canonical encoding of §6.

## Decisions taken

All accepted on the recommended option. The owner directed the token economy of §16, scope and review independence,
and accepted the disposition of the four external reviews of v1.

| Code | Accepted | ADR block |
|---|---|---|
| D-DIGEST | digest v1 with the canonical encoding of §6, adopted before the first stamp; legacy `rev` reproduced only in the M0 baseline; `digest-basis-changed` | [0001 D01](../adr/0001-trust-loop.md#d01) |
| D-EDITORIAL | an independent reviewer confirms the editorial class before `restamp --editorial` | [0001 D02](../adr/0001-trust-loop.md#d02) |
| D-METHOD-VERSION | the stamp records the method version; a release flagged `breaking` in the method manifest derives `method-changed` | [0001 D03](../adr/0001-trust-loop.md#d03) |
| D-STAMP-GATE | one eligibility predicate for `stamp` and `restamp` (§6) | [0001 D04](../adr/0001-trust-loop.md#d04) |
| D-REVIEW-RECORD | driver-written `run.toml` plus a validated `result.toml`; review copy built by the tool; derived `access`; contamination `no\|yes\|unknown` | [0001 D05](../adr/0001-trust-loop.md#d05) |
| D-REVIEW-RECORDS | one tool-written review file beside the article (`README.toml`); run folders in `.azvedi/reviews/`, out of git | [0001 D09](../adr/0001-trust-loop.md#d09) |
| D-ARTICLE-DATA | the data file keeps only what belongs to the article and cannot be computed again; derived data in `.azvedi/`, views in the reader | [0001 D09](../adr/0001-trust-loop.md#d09) |
| D-CITE-FORM, D-CITE-OLD | a statement taken from a source carries `[number, place]`, checked against a numbered list; older articles at their next rework | [0002 D07](../adr/0002-evidence.md#d07) |
| D-REVIEW-SEVERITY, D-REVIEW-LATE | major = misleads in what the article teaches; from the last round a late major finding on old text may be deferred | [0001 D10](../adr/0001-trust-loop.md#d10) |
| D-PLAN-IN-TOML | the plan is `[plan]` of `README.toml`, `[review]` stays the tool's; replaces `brief.md` | [0001 D11](../adr/0001-trust-loop.md#d11) |
| D-REVIEW-OUTCOME | an outcome that promises more than a right text gives is a major finding, not a blocking one | [0001 D12](../adr/0001-trust-loop.md#d12) |
| D-CHANGE-MAJOR | a serious finding of a change review quotes the false statement; a full review starts the rounds anew; a minor finding that needs new text is deferred | [0001 D13](../adr/0001-trust-loop.md#d13) |
| D-GRAPH-ENGINE | a small graph of azvedi's own; `alatyr` may replace it later | [0003 D06](../adr/0003-graph-similarity-plans.md#d06) |
| D-PLAN-LINKS | links of the prerequisites line add and order units; their circles are named, not refused | [0003 D07](../adr/0003-graph-similarity-plans.md#d07) |
| D-PREREQ-FORM | the list stays; `[[plan.prerequisite]]` for helpful and conditional ones | [0003 D08](../adr/0003-graph-similarity-plans.md#d08) |
| D-TRACK-FORM | targets and routes may name folders; no track means every unit | [0003 D09](../adr/0003-graph-similarity-plans.md#d09) |
| D-LEARNER-STATE, D-PROGRESS-PLACE | one file of progress, named in the contract; the reader writes it, the commands only read it | [0003 D10](../adr/0003-graph-similarity-plans.md#d10) |
| D-EFFORT | `[plan.effort]` gives the minutes of a study and of a revision for units that declare none | [0003 D11](../adr/0003-graph-similarity-plans.md#d11) |
| D-BYDATE-REST | hours left over in a by-date plan go to the units of the next target that does not fit, marked as unfinished by the deadline | [0003 D12](../adr/0003-graph-similarity-plans.md#d12) |
| D-READER-ROUTES, D-READER-SELFCHECK | the reader shows the declared tracks; a self-check with a hidden solution is recorded as an attempt | [0003 D13](../adr/0003-graph-similarity-plans.md#d13) |
| D-GENERAL-PHRASES | before the first review an agent that did not write the text looks for a counterexample to every general phrase | [0001 D16](../adr/0001-trust-loop.md#d16) |
| D-PHRASE-LEVEL | that check needs a strong model that is not the author; compared on the next article, dropped if it gains nothing | [0001 D17](../adr/0001-trust-loop.md#d17) |
| D-FIX-WORDING | a brief for a fix names the fault and what shows it; the general part goes first, a condition needs a proof; thoughts are numbered, not places | [0001 D18](../adr/0001-trust-loop.md#d18) |
| D-FIX-CHECK, D-FIX-CHECK-RULE | once per article, before the first review of changes, the changed phrases and code are checked for counterexamples | [0001 D19](../adr/0001-trust-loop.md#d19) |
| D-CLAIM-STATEMENT | a claim of the plan carries its sentence in `statement`, optional; `value` of a run may wait for the code | [0002 D11](../adr/0002-evidence.md#d11) |
| D-SRC-GIT | `sources add` takes one file of a `git:` source at its commit | [0002 D12](../adr/0002-evidence.md#d12) |
| D-PLAN-TOPICS | the plan holds `[[plan.topic]]`: each topic, how it is treated and the claims that carry it; `check` refuses a required topic without a claim | [0002 D13](../adr/0002-evidence.md#d13) |
| D-STAMP-RUNS | the data file lists every run a stamp stands on, with its mode, engine, model and effort | [0001 D15](../adr/0001-trust-loop.md#d15) |
| D-PLAN-OLD | an article without a plan gets one from an agent that has not read it, then is compared with it | [0001 D14](../adr/0001-trust-loop.md#d14) |
| D-WORK-ROUTES, D-WORK-TABLE, D-REVIEW-FALLBACK | one table `[work]`: executors per kind of work, tried in order, the machine's file over the project's; access failures remembered; worker-level work may end at the session's own model, a review never does | [0006 D06](../adr/0006-token-economy.md#d06) |
| D-WORK-KINDS | `azvedi work` runs `plan`, `gap-check`, `phrase-check`, `source-search`; for `write` and `edit` it only names the agent; the project says what may leave it | [0006 D07](../adr/0006-token-economy.md#d07) |
| D-RULES-COVERAGE | theses with probable sources from memory first, then checked and extended by the sources, the text last | [0005 D09](../adr/0005-packaging-attachment.md#d09) |
| D-SRC-WATCH, D-SRC-DOWNLOAD | the agent sees the end of a site's check by the tab's title; an open file is saved without asking | [0002 D10](../adr/0002-evidence.md#d10) |
| D-RULES-LAYERS, D-RULES-SELFCHECK, D-RULES-SEARCH, D-RULES-REST | rules split by reader; the method is not repeated in a project; where they differ the stricter rule wins; `[review].rules` for the reviewer | [0005 D09](../adr/0005-packaging-attachment.md#d09) |
| D-RULES-SEVERITY | a project rule marked `[major]` makes its breach a major finding | [0005 D10](../adr/0005-packaging-attachment.md#d10) |
| D-METHOD-CONTENT | the general rules of a good article are a page of the method, `content.md`, for the author and the reviewer | [0005 D11](../adr/0005-packaging-attachment.md#d11) |
| D-SRC-WINDOW, D-SRC-LABEL, D-SRC-INDIRECT | unread sources: sought alone, then with the learner before writing; numbered and labelled; never the only support of a required claim | [0002 D08](../adr/0002-evidence.md#d08) |
| D-LINK-WEB, D-LINK-LOCAL | an entry's title links the source's address; the link to a local copy is made by key where the article is shown (not built yet) | [0002 D09](../adr/0002-evidence.md#d09) |
| D-REVIEW-MODES | `full`, `change`, `evidence`, `upgrade`, `editorial`, `pre-check`; tool-computed impact set; snapshots | [0001 D06](../adr/0001-trust-loop.md#d06) |
| D-CHANGE-BASE | a change review starts from any reviewed text, stamped or not; the stamp rests on a chain of runs from a `full` or a stamped one | [0001 D04](../adr/0001-trust-loop.md#d04) |
| D-ENGINE-ADAPTER | the driver runs a declared adapter process; capabilities from a closed set, shown or the run fails, absent ones fail closed; `azvedi engines` | [0001 D07](../adr/0001-trust-loop.md#d07) |
| D-OFFLINE | the per-claim access gate of §8 | [0002 D01](../adr/0002-evidence.md#d01) |
| D-CARDS | a tool-verified card with context suffices; `span` at least for outcome-required formula, numeric and product-behaviour claims; `access` recorded per row | [0002 D03](../adr/0002-evidence.md#d03) |
| D-CORROBORATE | class + count, N = 2 by default, tightenable per theme; R4 on `web:` keys needs an online check | [0002 D02](../adr/0002-evidence.md#d02) |
| D-CLAIMS | the skeleton's `[[claim]]` inventory and article claim markers | [0002 D04](../adr/0002-evidence.md#d04) |
| D-FRESHNESS | refresh cadence per key scheme; `evidence-stale`; time sensitivity declared | [0002 D05](../adr/0002-evidence.md#d05) |
| D-GRAPH-STATE | in memory only; `graph` dumps on demand | [0003 D01](../adr/0003-graph-similarity-plans.md#d01) |
| D-GRAPH-V1 | `unit`, `requires`, `gap` only; three declaration states; byte-stable dump; the post-pilot deltas in the order of §9 | [0003 D02](../adr/0003-graph-similarity-plans.md#d02) |
| D-DECISION | similarity port + stdlib lexical default; embeddings and learned deciders through the external module's adapter | [0003 D03](../adr/0003-graph-similarity-plans.md#d03) |
| D-PROPOSALS | unacknowledged model edges never order a plan; the plan lists them as proposals (option C) | [0003 D04](../adr/0003-graph-similarity-plans.md#d04) |
| D-TRACKS | plans are computed per declared track; conditional edges filtered first; every plan explains its steps and blockers | [0003 D05](../adr/0003-graph-similarity-plans.md#d05) |
| D-PILOT | conclude the reference's seven-stage pilot with a written decision, then the M0 pilot | [0004 D01](../adr/0004-migration.md#d01) |
| D-RUBRIC-MAP | a contract marker map lets existing blocks satisfy equivalent rubric parts; missing self-checks are written | [0004 D02](../adr/0004-migration.md#d02) |
| D-PY-FLOOR | package floor 3.12; the reader port is rewritten to 3.12 syntax | [0004 D03](../adr/0004-migration.md#d03) |
| D-EXTRAS-ORDER | reader and charts move last, after wrappers and the method split | [0004 D04](../adr/0004-migration.md#d04) |
| D-M0-SLICE | first stamps at the coarsest scale (one engine, `full` mode, spend recorded), then change modes, budgets, coverage and the study and author plans close M0 | [0004 D05](../adr/0004-migration.md#d05) |
| D-A17-FAST | version 0.1 first: contract, `status`, `check`, unit template and author instruction, so that writing resumes before the review driver | [0004 D06](../adr/0004-migration.md#d06) |
| D-NEXT-RELEASE, D-READER-PORT | the reader is ported in five steps and enters the first release | [0004 D07](../adr/0004-migration.md#d07) |
| D-CORE-STDLIB | stdlib-only core | [0005 D01](../adr/0005-packaging-attachment.md#d01) |
| D-EXTRAS | charts and reader are extras | [0005 D02](../adr/0005-packaging-attachment.md#d02) |
| D-MODES | `package` + `path` + `vendored`; `submodule`/`subtree` when a consumer needs them | [0005 D03](../adr/0005-packaging-attachment.md#d03) |
| D-RECORD | a separate tool-written `.azvedi.toml` | [0005 D04](../adr/0005-packaging-attachment.md#d04) |
| D-AGENTS-BLOCK | `sync` keeps a short block in `AGENTS.md` that says what to open for which work; the method is not copied; replaces D-METHOD-DELIVERY | [0005 D12](../adr/0005-packaging-attachment.md#d12) |
| D-PROFILES | one learner profile in v1 (`unsystematic`) | [0005 D06](../adr/0005-packaging-attachment.md#d06) |
| D-RULES-LANG | a consumer runs in its user's language (new rule files, reports, material); only azvedi's own artifacts are English; existing rule files are not mass-translated | [0005 D07](../adr/0005-packaging-attachment.md#d07) |
| (owner directive) | token economy: levels of work, tools before tokens, verifiable worker output, escalation on signal | [0006 D01–D04](../adr/0006-token-economy.md) |
| (owner directive) | scope: the outline and the skeleton are verifier-level separate tasks with a package-owned preamble; memory is a scope basis | [0007 D01](../adr/0007-scope-and-review-independence.md#d01) |
| (owner directive) | review independence: cross-family first, same-family in a clean context when no other family is available | [0007 D02](../adr/0007-scope-and-review-independence.md#d02) |
| D-OUTLINE-ACCEPT | (a) the owner accepts after the coverage report; edges acknowledged separately | [0007 D03](../adr/0007-scope-and-review-independence.md#d03) |
| D-DELEGATE-HOOK | a hook registered by `init` and `sync` holds the main session to its role | [0006 D05](../adr/0006-token-economy.md#d05) |
| D-OUTLINE-DUAL | (a) two outline passes, one skeleton pass; merge by shared basis, then confirmed similarity | [0007 D04](../adr/0007-scope-and-review-independence.md#d04) |
| D-GAP-CHECK | a unit's plan is checked for gaps by a second strong pass before the text is written; a gap counts only when the outcome needs it | [0007 D07](../adr/0007-scope-and-review-independence.md#d07) |
| D-SECTION-REVIEW | how a section is cut into units is looked at when they are planned and when they are written; the owner decides; `check` notes an article over `[check].max_words` | [0007 D08](../adr/0007-scope-and-review-independence.md#d08) |
| D-COURSE-SCOPE | a new course is planned by the skill `azvedi-course` and `course.md` first; the outline tools of §17 follow after a trial | [0007 D09](../adr/0007-scope-and-review-independence.md#d09) |
| D-UNIT-PATHS | unit ids are NFC paths in any script; ASCII only for grammar keys and enums | [0008 D01](../adr/0008-identity-and-language.md#d01) |

D-REPO-LICENCE is settled (public, Apache-2.0).

## Open

No design code is open.

**Disposition of earlier backlog items.** A2, A3, A5, A7 → § 11 (answered); A4 → § 11 effort (partial: unit of
measure and location set — the skeleton, else a contract default per kind; calibration open); A6 → § 9
(co-requisite kind dropped from v1); A8, A9 → post-pilot (§ 9); A10 → § 6 digest v1; A11 → § 6 rename rule; A12 → § 6 covered paths; A13 → D-EDITORIAL; A14 → D-FRESHNESS (§ 8);
A15 → § 6 digest generation; A16 → § 6 stamp gate.

**Disposition of the superseded documents' open codes.** Their Open sections are closed here; none of them is open.

| Code | Disposition |
|---|---|
| D-CORE-STDLIB, D-EXTRAS, D-MODES, D-RECORD, D-METHOD-DELIVERY, D-PROFILES, D-RULES-LANG, D-CLAIMS, D-GRAPH-STATE | the same code, accepted (§ Decisions taken; D-CLAIMS redefined as the skeleton's inventory, D-GRAPH-STATE answered "in memory") |
| D-REPO-LICENCE | settled: public, Apache-2.0 |
| D-MIGRATION-ORDER, D-PILOT-ORDER | answered by §15, D-M0-SLICE, D-PILOT, D-EXTRAS-ORDER |
| D-PLAN-STATE | answered by §11: the package owns the learner-state schema, the consumer the file; plans are pure functions |
| D-BUILD-TRIGGER, D-GRAPH-VERB | answered by D-GRAPH-STATE: nothing is committed; `graph` dumps on demand (§14) |
| D-GRAPH-ONTOLOGY, D-GRAPH-SCOPE, D-ORDER-FROM-LINKS | answered by D-GRAPH-V1: closed kinds `unit`, `gap`, `requires`; links are navigation, never edges |
| D-GAP-UNITS | answered by §17: accepted outline items without a unit are `gap` nodes the author plan ranks |
| D-GAP-RESOLVE | answered by §6 and §9: a resolved gap changes the next plan, never a status — derived states read only digests, evidence ids, basis and method |
| D-ROUTE-SOURCE | answered by D-TRACKS: a route is an optional hand-declared tie-break list |
| D-MARKER-FORM, D-CASEFOLD, D-PREREQ-FORM | answered by §4 and §5: marker ids with aliases, NFC plus case folding, prerequisites under `marker.prerequisites` inside the digest |
| D-ANCHOR | answered for claims by D-CLAIMS (claim markers) and for headings by `[render].slug` (§4); term and rule anchors go with §9 item 2 |
| D-EVID-ID, D-REPRO-CADENCE, D-TOL | answered by §8: bound evidence ids, E5 rerun per review as the execution of record, value and tolerance per output in `[[execution]]` |
| D-STAMP-INPUTS | answered by the digest basis (§6); vocabulary inputs go with §9 item 2 |
| D-STAMP-NODESET | post-pilot, §9 item 1 |
| D-VOCAB, D-VOCAB-REOPEN, D-DOMAIN, D-RECOG, D-GATE | post-pilot, §9 item 2 |
| D-SERIES | post-pilot, §9 item 3 |
| D-CONNECT-GATE | post-pilot with the hub report (§9 "Also deferred"); no connectivity thresholds in v1 |

## Resume point

**Written:** this consolidated design, its specification, and the ADRs 0001–0008 that record the accepted codes,
including the disposition of the four external reviews. The specification is accepted. **Built:** the parity baseline
(A17.1): the exact one in the reference, a synthetic one in `tests/parity/`. The authoring slice 0.1
(D-A17-FAST): the two accepted schemas, `azvedi new`, `check` and `status`, the unit template and `method/author.md`.
The digest of §6 (`status/digest.py`,
spec R4), the three
accepted record schemas (`run`, `result`, `stamp`; D-A17-RUN-FIELDS), the stamp gate with `stamp` and
`restamp --basis`, and the derived states of `status` are built. The gate refuses what later steps bring: corroborated
evidence (E6), change and editorial modes; it does not bind source versions yet. `check` does not yet compare a written
`verified` with its stamp (spec R5.6, R5.7, R5.9): that waits for the end of the authoring trial in the reference.
A minimal review (D-A17-NEXT) is built and has run on one real unit: `azvedi review` takes the text of local source
copies, reruns the code, and has an engine of another family solve the self-check and then review. Not built: a sandbox
for the rerun, the assumed author family, locator-level spans, source freshness and E6, every mode but `full`.

The authoring trial is over; its report is input for the next step. The local library ([library.md](library.md),
ADR 0009, A17.20) is built: catalogue, `update`, `duplicates`, `hints`, `find` over full text, `read`, and
`lib:` keys in `check` and `review`. Attachment (A17.10) is built. A run holds the moment it
started (`at` in `run.toml`); older runs hold none, so the round count of R35 orders runs by folder number.

`azvedi sources todo|mark|add` (A17.21, spec R38), `azvedi status --json` (A17.13, first step, spec R39) and the
delegation hook (A17.22, spec R40) are built and accepted; the hook is on in the reference (`enforce`). Work in progress and its order are in
[TASKS](../../_aitna/TASKS.md), not here.
