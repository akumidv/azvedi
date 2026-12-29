# ADR 0001 — The trust loop: digest, stamp gate, review record, editorial restamp, method version

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §6, §7. Blocks are accepted commitments; open questions stay in the design.

The single core value of azvedi is a status that cannot lie: only the tool writes `verified`, and only for the exact
content an independent review saw. Seven choices fix what that content is (the digest), when a change may keep its
stamp without a full re-review (the editorial restamp), how a stamp relates to the method it was judged against
(the method version), what the tool demands before it stamps (the stamp gate), what a review run leaves behind for that
gate to read (the review record), which kinds of review exist for a unit already stamped or partly changed (the
review modes), and how the driver runs a reviewing engine and knows what it could see (the engine adapter). The
measured delta base (design §2) shapes them all: the reference project (`exam_preparing`) has 257
units, every status line is `draft`, and no stamp exists on any branch.

<a id="d01"></a>
### D01 — Digest v1, adopted before the first stamp

Decision-ID: DEC-0001/D01 · Code: D-DIGEST

- **Scope:** the content digest that binds a stamp to a unit (`status/`), its canonical encoding, and its relation to
  the reference's legacy fingerprint `rev`.
- **Premises:** zero stamps and empty learner state in the reference (design §2), so no document depends on the legacy
  `rev`; the legacy `rev` collapses Markdown whitespace, removes the status line with a Russian regex inside its hash
  path, and has no golden values in tests (§2, Grounds "Language-neutral parsing"); an encoding left underspecified
  (path form, separators, Unicode form, what counts as excluded metadata) lets two implementations disagree on the
  same unit.
- **Choice:** digest v1 of §6 — sha256 over a canonical encoding. Covered files are sorted by NFC unit-relative POSIX
  path in code-point order; each record is an 8-byte big-endian length of the UTF-8 path, the path, an 8-byte length
  of the content, the content. Content is UTF-8, NFC, BOM removed, line endings LF. Markdown keeps block structure;
  intra-paragraph whitespace runs collapse to one space except inside inline code spans; hard line breaks (two
  trailing spaces or a backslash) are kept as a canonical marker; fenced code is kept exactly. Code and data keep
  their exact bytes after LF (trailing whitespace is not stripped); binary files keep raw bytes. Only the single status
  line (located via `marker.status`) and tool-generated blocks between `<!-- azvedi:generated -->` markers are removed;
  nothing else is excluded metadata. The covered set is every file under the unit folder minus the contract's
  exclusion globs for that unit kind and minus the subtrees of descendant units found by discovery, so a section or
  theme digest covers only its own files, by construction. The stamp records the generation (`d1`) and a basis hash
  over the digest-relevant contract keys (`marker.status` aliases, exclusion globs). The legacy `rev` is reproduced
  only in the M0 baseline, for comparison.
- **Alternatives rejected:** (b) keep the legacy `rev` forever — it ties the hash to a natural-language regex and loses
  block structure; (c) carry both digests — complexity that protects zero documents (Grounds); (d) hash raw bytes
  only — a prose rewrap would become a substantive change needing a full review, which the Markdown normalisation
  exists to avoid.
- **Consequences:** the reference adopts v1 before its first stamp (§15 step 3); baseline outputs must match except
  the digest generation (spec R21); a new or removed file changes the digest; paths are unit-relative, so a move keeps
  the digest and the stamp, while links must resolve and prerequisites naming the old id need an alias-map entry; a differing generation or basis derives
  `digest-basis-changed` — the package keeps every shipped generation, so `status` still compares under the recorded
  generation and aliases, and `restamp --basis` rebinds to the current basis without review only when the digest under
  the recorded basis matches; golden digests are pinned in tests; any later normalisation change is a new generation,
  detectable rather than silent. D-A17-DIGEST-EXCLUDE (a): the exclusion globs are `digest_exclude` in each `[[units]]`
  group; the package default leaves out hidden files and `__pycache__`, and a consumer adds rendered output its own code
  makes (the reference: `charts/*.html`, `charts/*.png`), so a redraw never voids a review, at the price that a damaged
  picture goes unnoticed by the digest.
- **Reconsider if:** a stamp is ever written under the legacy `rev` before v1 lands — adoption is free only while no
  stamp exists.
- **Links:** design §2, §6, §15; spec [R4, R5, R6.4, R21.1](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — An independent reviewer confirms the editorial class

Decision-ID: DEC-0001/D02 · Code: D-EDITORIAL

- **Scope:** `restamp --editorial` — binding a new digest to an existing stamp without a full change review.
- **Premises:** every change outside excluded metadata (the status line and generated blocks, D01) derives
  `changed-after-review` (§6); the `change-class` point of §10 is a proposal accepted by the independent reviewer,
  never by the author.
- **Choice:** `restamp --editorial` binds the new digest only after an independent reviewer confirms the diff is
  editorial, and records the reason. A pure rename is editorial only if contents are identical and every link
  resolves. A change limited to excluded metadata keeps the stamp without a restamp.
- **Alternatives rejected:** (b) the author's own classification with a recorded reason — the author would certify
  their own change, which the tool-only trust loop (§1) exists to prevent.
- **Consequences:** the restamp path needs a confirming report; the rename rule needs the link check; a similarity
  `change-class` proposal may pre-sort diffs but never confirms one.
- **Reconsider if:** the M0 pilot measures editorial confirmations as a dominant review cost with no confirmation ever
  overturning the author's class.
- **Links:** design §6, §10; spec [R7](../specs/azvedi.spec.md); backlog A13.

<a id="d03"></a>
### D03 — The stamp records the method version

Decision-ID: DEC-0001/D03 · Code: D-METHOD-VERSION

- **Scope:** the binding between a stamp and the version of the method (rubric, review checklist and its adversarial
  variant, outline and skeleton preambles, label-catalogue schema) it was reviewed against.
- **Premises:** the method texts ship in the package and change with its versions (design §3, §14); the rubric is the
  same for every goal (§5), so a breaking rubric change affects every stamped unit at once.
- **Choice:** the method manifest carries one version and a `breaking` flag per release; the stamp and the review
  report record `method_version`; when a later release is flagged `breaking` for a part the unit is reviewed against,
  `status` derives `method-changed` as an informational flag. It does not revoke `verified`.
- **Alternatives rejected:** (b) no binding — a rubric change would be invisible against existing stamps.
- **Consequences:** the report header and stamp record gain the field; `method-changed` never blocks a plan or a
  stamp by itself; the rubric is normative in design §5 until the method split moves it into `method/`, which then
  owns it.
- **Reconsider if:** consumers need a breaking rubric change to force re-review rather than inform.
- **Links:** design §6, §7; spec [R5, R6, R12](../specs/azvedi.spec.md).

<a id="d04"></a>
### D04 — One eligibility predicate for `stamp` and `restamp`

Decision-ID: DEC-0001/D04 · Code: D-STAMP-GATE

- **Scope:** the conditions under which `stamp` and `restamp` write a stamp record, and how `verified` is derived.
- **Premises:** the stamp is the only writer of `verified` (§6); a gate that checks only that rows and dispositions are
  present lets a deferred blocking finding, a `partial` row or a hand-made report through.
- **Choice:** the tool stamps only when all ten hold: (1) a driver-written run (D05) in a stamp-eligible mode (D06),
  never `pre-check`; (2) reviewed digest = current digest, and in change, evidence and editorial modes base digest =
  stamped digest — for an editorial batch, for every `(unit id, base, target)` element of the run; (3) independence
  and contamination meet D05 and [0007 D02](0007-scope-and-review-independence.md#d02); (4) `check` was green at the
  reviewed digest, as recorded in the run, including the rubric parts (design §5) and the labels each accepted row
  requires (`label.corroborated` for R4, `label.unresolved` for R5); (5) the claim inventory is confirmed complete
  ([0002 D04](0002-evidence.md#d04)) and every outcome-required claim has a row with outcome `supports` — `partial`,
  `contradicts` and `not-opened` never accept; the claim is narrowed and re-reviewed — at a rung and evidence kind its
  claim kind allows, with `access` meeting [0002 D03](0002-evidence.md#d03) and R4 web lines checked online; (6) no
  blocking finding (one the reviewer marks as affecting the outcome or an outcome-required claim) unless `fixed`, and
  every major finding has a disposition `fixed|rejected|deferred` with a reason, written at verifier level by the
  triage step and never by the author engine, `fixed` proven by a later change review; (7) every computed claim has a
  passing E5 rerun in the sandbox, the execution of record; (8) the offline conditions of
  [0002 D01](0002-evidence.md#d01) hold; (9) no answer-bearing file was in the review copy, and where the unit has
  one, the driver's log shows the reviewer's attempt recorded before the answer was served (D05); (10) in change modes
  every tool-computed hunk has a disposition, the impact set was in the pack and the reviewer answered
  `impact_bounded = yes`. `coverage_confirmed` is reported, not gated: an article that does not deliver its outcome
  fails through a blocking finding (6). `verified` is derived from the stamp record plus a digest match, never from
  the written status line. D-A17-STAMP-PLACE (d), its place
  replaced by [D09](#d09): the record is `stamp.toml` in the accepted run's directory, and the
  tool-written status line points to it (date, engine, first 12 digits of the digest, run id). D-CHANGE-BASE (a): the
  base of a change run is the text of any earlier driver run of the unit, stamped or not. The stamp then rests on a
  chain: it starts with a `full` run or a stamped one, each change run's base digest is the digest reviewed by the run
  before it, and the last reviewed digest is the current one. Conditions 1, 3, 4, 9 and 10 hold for every run of the
  chain, and its independence is the lowest in it; conditions 5 to 8 are judged on the chain as a whole: a claim takes
  its row and its rerun from the latest run that has one, and a finding marked `fixed` is proven by a later run of the
  chain that is given it and answers that it is resolved or obsolete; silence proves nothing. A claim in the impact set of
  a run takes no row from before that run.
- **Alternatives rejected:** (b) the earlier gate (digest match plus presence of rows and dispositions) — a deferred
  blocking finding, a `partial` row or a hand-made report could stamp; (c) the reviewer's verdict decides — a model,
  not the tool, would decide the stamp. For the place of the record: a separate tree of stamps — it has to follow every
  move of a unit; a hidden file in the unit folder — unseen by the reader and easily left out of a commit; front matter
  — the status is written twice and shows as a table on GitHub. For the base of a change run: only a stamped text — every
  round before the first stamp would be a full review, and that is where most rounds are; a stamp after fixes with no
  further review — an error in the fix itself would pass.
- **Consequences:** `stamp` names the first failing condition and the claim or finding it concerns; only `draft` is
  hand-written — `check` fails a `verified` word with no stamp record and any derived word in a status line, and warns
  when a stamped unit's line still says `verified` after a change; the E5 sandbox runs the command of the claim's
  `[execution.<id>]` record (command, inputs, outputs, a tolerance per output, timeout, environment, network policy)
  on copied inputs with a timeout and a cleared environment, and records execution id, command, input digests, exit
  status, output digest and each output value against its tolerance.
- **Reconsider if:** the pilot shows the predicate refusing sound reviews at a cost above the defects it stops.
- **Links:** design §6, §7, §8; spec [R6](../specs/azvedi.spec.md).

<a id="d05"></a>
### D05 — A driver-written run record and a tool-built review copy

Decision-ID: DEC-0001/D05 · Code: D-REVIEW-RECORD

- **Scope:** what a review run leaves behind, who writes each part, and what the reviewing engine can see.
- **Premises:** the stamp gate (D04) must read facts no model can misreport — engines, independence, what was read; a
  reviewer in a working tree sees prior reports, scratch areas and instruction files.
- **Choice:** a run has two parts. `run.toml` is written only by the driver: run id, mode, unit id (in the editorial
  mode, the batch list of `(unit id, base, target)` elements), base and reviewed digests, pack and checklist digests,
  method version, author engine and family (from the authoring spend record, else the contract's author-level family
  recorded as `assumed` — the case for the first stamps, before measurement adapters exist), reviewer engine and
  family, independence, session id, the adapter's declared and shown capabilities (D07), the spans served per key,
  the self-check attempt record and the answer reveals in their order, E5 rerun records, contamination
  `no|yes|unknown`, and a spend block (per call: level, kind, engine, input, cached input, output, reservation, source
  `reported|estimated`, escalation trigger). `result.toml` is the reviewer's structured output, validated against the
  schema: findings, sources-checked rows, triage, hunk dispositions, inventory confirmation, the self-check attempt
  and the editorial-class confirmation. `report.md` is rendered from both. `access` per row is derived from the spans
  the driver served, never written by the reviewer. The review copy is built by the tool in a temporary directory
  from the current covered files plus the pack — no git checkout, no prior reports, no scratch, no consumer
  instruction files beyond the materialised method; sources are not in it and are requested as spans through the
  tool. Answer-bearing files (the contract's `answers` globs) are not in it either: the reviewer submits its own
  attempt with `azvedi pack attempt`, which the driver records with its digest, and only then does `azvedi pack
  reveal` serve the answers, logged in order.
- **Alternatives rejected:** (b) one model-written report with a self-reported header — a mistaken or fabricated
  header stamps; (c) a git worktree as the review copy — it carries prior reports, scratch areas and instruction files,
  and cannot show uncommitted edits.
- **Consequences:** D-A17-RUN-FIELDS (a), its places replaced by [D09](#d09): `run.toml` (the driver), `result.toml`
  (the reviewer and the triage), `stamp.toml` (what was accepted; now `[review]` of D09) and `snapshot.json`, a copy of the reviewed text for a later change review, kept in
  one file so that no tool takes it for material; `[review].runs` names the folder. `stamp`
  accepts only a run the driver wrote; contamination is `no` when the adapter's log shows
  only reads inside the copy, `yes` on a forbidden read and `unknown` when the adapter keeps no read log; `unknown`
  refuses a `same-family-clean` stamp and is recorded for `cross-family`
  ([0007 D02](0007-scope-and-review-independence.md#d02)); schema files for every machine record ship in
  `templates/schemas/`.
- **Reconsider if:** harness adapters cannot supply session ids or read logs, so every same-family run is `unknown`.
- **Links:** design §7, §8; spec [R12](../specs/azvedi.spec.md).

<a id="d06"></a>
### D06 — Review modes, scoped by a tool-computed impact set

Decision-ID: DEC-0001/D06 · Code: D-REVIEW-MODES

- **Scope:** the kinds of review pack and run, and when a pack for an already stamped digest is allowed.
- **Premises:** a stamped unit can still need review — after evidence changes, for a higher-independence engine, or to
  confirm an editorial class; a reviewer handed only the changed lines cannot see a dependent claim whose premise
  changed.
- **Choice:** modes `full`; `change` (base snapshot, tool-computed hunks over normalised content, impact set, previous
  findings and dispositions extracted verbatim by the tool); `evidence` (text digest unchanged, `evidence-changed` or
  `evidence-stale`: only the affected claims, their cards and rows); `upgrade` (a stamped `same-family-clean` unit
  reviewed by a higher-independence engine, full pack); `editorial` (confirm the class of one diff or a declared batch
  across units, listed in the run as `(unit id, base, target)` elements; `restamp --editorial` rebinds only the units
  whose element passes); `pre-check` (the unit's files, its skeleton and claim inventory, and the tool results with
  every check warning; the checklist's mechanical part only; never stamps). A pack for a stamped digest is refused
  only in `full` or `change` mode at the same or lower independence with no new signal — a changed method or
  checklist digest, a changed bound evidence id, a finding the owner opened against the stamped digest, or an engine
  of higher independence. The impact set holds the sections containing
  hunks, claims whose text, row or bound evidence changed, claims whose `depends_on` reaches a changed claim, and the
  outcome, example and self-check sections always; the reviewer may widen it and answers `impact_bounded`, where `no`
  requires a full review.
- **Alternatives rejected:** (b) never re-review a stamped digest — blocks the independence upgrade, evidence-only
  review and the pilot comparison; (c) review only the changed hunks — an edited premise invalidates unchanged
  dependents; (d) a full review for every change — pays a full pass per edit.
- **Consequences:** every run stores the normalised covered content it reviewed as a snapshot (consumer state), so a
  change run can start from any of them (D-CHANGE-BASE, [D04](#d04)); without the base snapshot change mode is refused and a full review runs; the run records its mode
  (D05) and the stamp gate checks it (D04).
- **Reconsider if:** scoped reviews in the pilot miss defects that full reviews catch.
- **Links:** design §6, §7, §16; spec [R6, R24](../specs/azvedi.spec.md).

<a id="d07"></a>
### D07 — The driver runs a declared engine adapter whose capabilities are shown

Decision-ID: DEC-0001/D07 · Code: D-ENGINE-ADAPTER

- **Scope:** how the review driver invokes a reviewing engine, and what a run may claim about the engine's isolation,
  reads and usage.
- **Premises:** gate conditions (3) and (9), contamination (D05) and the spend block rest on facts only the process
  running the engine can show; harness neutrality (AGENTS.md) forbids requiring one harness.
- **Choice:** the driver never calls a model API itself: it runs the adapter command the contract declares for the
  engine, a plain process given the pack, the copy directory and the run directory, which writes the reviewer's
  output to the run directory. The adapter declares its capabilities from a closed set: `fresh_process` (no inherited
  session, transcript or memory), `cwd_confined` (the engine's working directory is the copy), `read_log` (every file
  read and tool call, written to the run directory), `session_id`, `usage` (token counts per call). A declared
  capability is shown by its output or the run fails; an undeclared one counts as absent. Absence fails closed: no
  `read_log` makes contamination `unknown`; no `usage` records the reservation as spend, marked `estimated`. A
  stamp-eligible run needs `fresh_process` and `cwd_confined`; `same-family-clean` also needs `read_log` and
  `session_id`; without them the run is `pre-check` at most. `azvedi engines` prints, for each declared engine, its
  capabilities and the highest independence it can reach; the package ships adapter templates per supported harness
  with their capabilities stated, and none is required.
- **Alternatives rejected:** (b) trusting the harness to isolate — four gate conditions would rest on an undefined
  interface; (c) supporting a single harness — breaks harness neutrality.
- **Consequences:** `[engines.<id>]` in the contract carries the adapter and its declared capabilities (design §5);
  `run.toml` records the declared and shown capabilities (D05); in a plain shell a stamp-eligible review still runs
  through the driver and an adapter, so no harness is required (§16).
- **Reconsider if:** no supported harness can show `fresh_process` and `cwd_confined`.
- **Links:** design §7, §14, §16; spec [R33](../specs/azvedi.spec.md).

<a id="d08"></a>
### D08 — Fixing after a review stops after three rounds

Decision-ID: DEC-0001/D08 · Code: D-REVIEW-ROUNDS

- **Choice:** the method gives consumers a common stopping rule (`method/revise.md`): at most three repeated checks, after
  which minor findings are deferred in the review file ([D09](#d09)); a wrong fact or a `blocking` finding is never waived. `review.max_rounds`
  in the contract changes the number, default 3.
- **Alternatives rejected:** a rule in each consumer — every project would rediscover it; two rounds — the reference's
  pilot needed a third; no limit — each fix adds text, and new text adds small findings.
- **Consequences:** `review` says which round it runs and points to the rule at the last one; it does not refuse a run,
  and the stamp gate is unchanged.
- **Reconsider if:** measured rounds show that a third check rarely finds a real error.
- **Links:** spec [R35](../specs/azvedi.spec.md).

<a id="d09"></a>
### D09 — One data file beside the article holds what stays of a review; the working files stay out of the project

Decision-ID: DEC-0001/D09 · Code: D-REVIEW-RECORDS, D-ARTICLE-DATA

- **Scope:** what stays of a review after the stamp, where, and where a review keeps its files until then. Replaces the
  places named by D-A17-STAMP-PLACE ([D04](#d04)) and D-A17-RUN-FIELDS ([D05](#d05)); what a run records is unchanged.
- **Premises:** after a stamp the tool reads of a run only who reviewed what; reports, fixed findings and copies of the text
  have done their work, about 20 KB per run in the first trial. Five things are still needed: the accepted digest with its
  basis, who reviewed at which model and effort, the evidence of every claim, the rejected remarks with their reasons, and
  the deferred ones.
- **Choice:** (b) `stamp` writes these five into one file beside the article, named after it: `README.md` has
  `README.toml`. The pair works as code and its test do: `brief.md` states what the unit promises, the review file
  what was confirmed. Only the tool writes it; a checksum in it lets `check` report an edit by hand. It never belongs to
  the covered files, so it changes no digest and no reviewer reads it as material. The status line keeps date, engine and
  the first 12 digits of the digest. The runs live in `.azvedi/reviews/` (`[review].runs`), a folder that ignores itself in
  git. A change review takes its base text from there, else from the project's git history, else a full review is needed.
  At the stamp every remark not rejected is deferred: the text of the unit is not touched for it. The next reviewer is
  given the rejected and the deferred remarks.
- **Alternatives rejected:** (a) a folded section at the end of the article — 20 to 40 technical lines in every article, in
  the way of each edit; (c) all run folders committed — almost all of it is never read again; (d) the status line alone —
  the evidence of claims and the reasons of rejections are lost, and the next review repeats the work.
- **Consequences:** the file moves with the unit and needs no id of its own; a review that is not finished cannot go on on
  another machine; the checksum shows an accident, not a forgery, as the committed run folders did not either; one file
  more per reviewed article. The short name (not `README.review.toml`) is the owner's choice: a TOML file named after an
  article is always its data file. The file is the
  article's technical data, not the review's alone: the review owns the table `[review]` with its own checksum, a later
  use adds a table of its own, and each writer leaves the other tables as they are.
  D-ARTICLE-DATA (a): the file holds only what belongs to the article and cannot be computed again (the review, later tags
  and links). Embeddings and other derived data go to `.azvedi/`, out of git; what the learner viewed stays in the reader's
  own state. Rejected: all of it in the file — each view would be a change in git, and vectors would outweigh the text; a
  digest of the views in the file — personal data in the repository, possible later as a table of its own. No stamp exists yet, so nothing is migrated.
- **Reconsider if:** learners need the deferred remarks in the article itself, or reviews are shared between machines.
- **Links:** design §6, §7; spec [R41](../specs/azvedi.spec.md).

<a id="d10"></a>
### D10 — A major finding misleads in what the article teaches; late ones may wait

Decision-ID: DEC-0001/D10 · Code: D-REVIEW-SEVERITY, D-REVIEW-LATE

- **Scope:** which findings stand in the way of a stamp, and when a review of one article ends.
- **Premises:** one article went through six reviews by one model with 26 major findings, and the last still found six
  ([measurements](../measurements/review.md), runs 22, 28, 38 to 41). The findings were mostly true, many of them about edge cases,
  and most of the last ones about text that earlier runs had read. "A real error or gap that misleads" has no end.
- **Choice:** D-REVIEW-SEVERITY (a): a finding is `major` when a reader who trusts the text errs in what the article teaches or in
  an ordinary task of its topic; an edge case is `minor`. A wrong fact or formula in the main case stays `blocking`. An answer
  that withholds the stamp by itself (an incomplete list of claims, an unconfirmed coverage, a `partial` row) needs
  a major or blocking finding that says why. A review names every blocking and major finding; only minor ones have a limit.
  D-REVIEW-LATE (a): from the last round on (`review.max_rounds`), the triage may defer a major, not blocking finding, with its reason, when
  the place it names already stood in the text an earlier run reviewed. A finding about changed text is fixed.
- **Alternatives rejected:** the wide meaning of major — strict, but an article with calculations may never end; fixing
  every late finding — each fix is new text with new findings (8 of 9 majors of earlier repeated reviews came from fixes).
- **Consequences:** a rare inaccuracy may stay in a verified article, recorded with its reason in the data file ([D09](#d09)) and shown to
  the next reviewer. The tool checks the round and the place; whether the case is an edge one the triage judges.
- **Reconsider if:** learners meet deferred findings as errors in ordinary tasks, or articles still do not end in three rounds.
- **Links:** [D08](#d08); spec [R6, R12, R24](../specs/azvedi.spec.md).

<a id="d11"></a>
### D11 — One data file holds the plan and the review of an article

Decision-ID: DEC-0001/D11 · Code: D-PLAN-IN-TOML

- **Scope:** where the plan of a unit (outcome, claims, runs of code) is kept. Amends [D09](#d09), which kept it in `brief.md`.
- **Premises:** `brief.md` is a TOML block in a Markdown file with nothing else in it, in all five units that have one, and
  since D09 a TOML file lies beside the article anyway.
- **Choice:** (a) the plan is the table `[plan]` of `README.toml`, with `[[plan.claim]]` and `[[plan.execution]]`; `[review]` stays the
  stamp's and stands last. The author writes `[plan]`, the tool only `[review]`, and each leaves the other's text as it is. The digest covers
  the values of `[plan]`, not its comments or layout, and nothing of `[review]`: a changed claim reopens the article, a stamp does not.
- **Alternatives rejected:** two files, `brief.toml` and `README.toml` — clear owners, but two service files per article; `brief.md`
  as it is — TOML hidden in Markdown.
- **Consequences:** `brief.md` is no longer read; the five units are converted once, while none has an azvedi stamp. An author who
  erases `[review]` leaves a status line with no record, which `check` reports. The reviewer is given `[plan]` without `[review]`.
- **Reconsider if:** agents damage `[review]` often while editing the plan.
- **Links:** design §5, §6, §8; spec [R41](../specs/azvedi.spec.md).

<a id="d12"></a>
### D12 — An outcome that promises more than a right text gives is a major finding

Decision-ID: DEC-0001/D12 · Code: D-REVIEW-OUTCOME

- **Scope:** the severity of one finding that [D10](#d10) left open.
- **Premises:** the check of the new severities ([measurements](../measurements/review.md), run 44) met an outcome wider than its article,
  and the definitions of `blocking` and `major` both fitted it.
- **Choice:** (a) it is `major`: the article gets no stamp until the outcome is narrowed or the text extended. A text that is itself
  wrong in the main case stays `blocking`.
- **Alternatives rejected:** `blocking` — puts an unkept promise above a real error in the text; `minor` — the article would be
  stamped without delivering its outcome.
- **Consequences:** a right text may wait for its stamp because of one line of the plan; narrowing that line is a cheap fix.
- **Reconsider if:** authors narrow outcomes until they promise nothing the learner needs.
- **Links:** [D10](#d10); [method/review.md](../../src/azvedi/method/review.md).

<a id="d13"></a>
### D13 — A change review holds a stamp back only for a false statement it quotes

Decision-ID: DEC-0001/D13 · Code: D-CHANGE-MAJOR (accepted as G-REVIEW-FIXES3)

- **Scope:** serious findings of a change review and the count of rounds. Extends [D08](#d08) and [D10](#d10).
- **Premises:** the first stamp of the reference (ds 03.05, 2026-12-28) took one full and two change reviews. All three major findings of the change reviews came from
  the fix of one minor finding; two of them asked for more words beside a right statement, one with a counterexample outside the condition of
  the statement. The tool said "round 8 of 3", because it counted the runs before the full review.
- **Choice:** a `major` or `blocking` finding of a change review quotes the misleading statement, and the tool checks that the quote stands in the text;
  a full review starts the rounds anew; a minor finding that only new text would fix is deferred by default; a finding names the project rule it comes from.
- **Alternatives rejected:** the tool lowers a finding without a quote to minor — a program would then overrule the reviewer.
- **Consequences:** one more question to the engine when a quote is missing. A full review can be used to win rounds; its price limits that.
- **Reconsider if:** change reviews let real errors pass as minor.
- **Links:** spec [R49](../specs/azvedi.spec.md); [method/revise.md](../../src/azvedi/method/revise.md).

<a id="d14"></a>
### D14 — An article without a plan is planned blind, then compared

Decision-ID: DEC-0001/D14 · Code: D-PLAN-OLD (accepted as D-REF-OLD-REVIEW (b) and G-PLAN-OLD)

- **Scope:** articles written before the plan existed. Extends [D11](#d11).
- **Premises:** a review needs a plan, and 257 of the 383 units of the reference are articles without a plan. The owner's concern: such an article may not cover its topic.
- **Choice:** an agent that has not read the article writes the plan from the topic and the sources; the article is then compared with it, and the main session
  decides on every difference. Done when an article is reworked or needs a stamp.
- **Alternatives rejected:** a plan read off the article — it repeats the gaps; keeping the old review tool for such articles — two tools and two meanings of
  "verified".
- **Consequences:** each old article costs a plan and a comparison before its review. That the planner did not look is a rule of its brief, not
  checked by the tool.
- **Reconsider if:** the comparisons find nothing missing in several articles in a row.
- **Links:** spec [R48](../specs/azvedi.spec.md); [method/author.md](../../src/azvedi/method/author.md).

<a id="d15"></a>
### D15 — A stamp lists the runs it stands on

Decision-ID: DEC-0001/D15 · Code: D-STAMP-RUNS

- **Scope:** the `[review]` table of the data file. Extends [D09](#d09).
- **Premises:** the first stamp of the reference stands on a full review at effort `high` and two change reviews at `medium`; the table named only the last run,
  so the article looked less thoroughly reviewed than it was. The run folders are not in git.
- **Choice:** `[[review.runs]]`, oldest first: id, mode, engine, model, effort. `reviewer` stays the engine of the last run. The next stamp of a chain goes on from the
  list; a full review starts a new one.
- **Alternatives rejected:** the effort of the full review in place of the last — it hides that the changes were reviewed with less; leaving it — the record misleads.
- **Consequences:** a few more lines per article. A stamp made earlier stays valid and gets the list with its next stamp.
- **Reconsider if:** the lists grow long because full reviews become rare.
- **Links:** spec [R41](../specs/azvedi.spec.md).

<a id="d16"></a>
### D16 — General phrases are checked for a counterexample before the review

Decision-ID: DEC-0001/D16 · Code: D-GENERAL-PHRASES

- **Scope:** the author's steps before the first review. Extends [D14](#d14).
- **Premises:** in the trial on an older article (backtesting 04.02, five runs) five of the six major findings were one kind: a statement true under a
  condition and written as a general one. One of them was quoted correctly from a book. The first full review reported two of the six;
  the blind plan found none.
- **Choice:** (a) an agent that did not write the text lists the general statements and the advice, and looks for a counterexample to each; the main session
  decides. An economical model does it (replaced by [D17](#d17)). A thesis taken from a source is asked whether it is true in general or only in the source's case.
- **Alternatives rejected:** (b) a second full review every time — dearer and late, after the fixes; (c) leaving it to the rounds — one such phrase
  costs a round. A limit over all rounds since the stamp was not proposed: the second full review of the trial found a real major finding.
- **Consequences:** one more pass per article. Its use is not measured yet: the next article records how many rows were accepted and how many major findings of
  this kind the review still made.
- **Reconsider if:** the review goes on finding such phrases after the pass, or the pass returns mostly noise.
- **Links:** [method/author.md](../../src/azvedi/method/author.md), step 6; [method/revise.md](../../src/azvedi/method/revise.md).

<a id="d17"></a>
### D17 — The check of general phrases needs a strong model

Decision-ID: DEC-0001/D17 · Code: D-PHRASE-LEVEL

- **Scope:** who does the check of [D16](#d16). Replaces its sentence "An economical model does it"; the rest of D16 stays.
- **Premises:** the first measured use, on backtesting 05.02. A worker-level model (Haiku) returned 59 rows, 19 of them accepted, for
  114 thousand tokens of new input, 1.14 million read from the cache and 38 thousand of output. The full review after it
  still made 12 major findings, 8 of them of this very kind; over all review runs so far there were 10. Finding the case in which a phrase fails is judgement, and by
  [0006 D01](0006-token-economy.md#d01) judgement belongs to the verifier level.
- **Choice:** (a) a strong model that is not the author. In the reference the session's own strong model comes first. The next article, backtesting 05.01, is the comparison.
- **Alternatives rejected:** (b) the same level with a longer instruction — the instruction already asks for a counterexample to each phrase; (c) dropping the check — kept as
  the way back if the comparison shows no gain.
- **Consequences:** `phrase-check` of `azvedi work` takes a verifier-level engine or the `strong` agent; a worker-level engine registered for it is passed over with the reason. The
  check becomes dearer, by how much is measured on 05.01. One article measured so far; the comparison will be two different articles, not one text checked twice.
- **Reconsider if:** on 05.01 the full review still finds as many major general phrases: then the step is dropped (option c).
- **Links:** [D16](#d16); [method/author.md](../../src/azvedi/method/author.md), step 6; spec [R54.8](../specs/azvedi.spec.md).

<a id="d18"></a>
### D18 — A brief for a fix names the fault, not the new phrase

Decision-ID: DEC-0001/D18 · Code: D-FIX-WORDING

- **Scope:** how a finding or a row of the check of general phrases ([D16](#d16)) becomes a changed text.
- **Premises:** in three articles of the reference at least 7 of 23 major findings were about wordings the main session itself had put into a brief or an acceptance.
  A condition invented to save a general phrase is a new general phrase. One thought repeated in five places was counted, and fixed, as five.
- **Choice:** (a) three rules. A brief says what is wrong and what shows it; a phrase it proposes is marked "check for a counterexample". The general part is removed
  first, and a condition is added only when the text proves it or an opened source states it. The table of the check numbers thoughts, not places, and its condition is a hint.
- **Alternatives rejected:** (b) a ready phrase in the brief, checked by the main session — the session that worded it does not see its fault; (c) no change.
- **Consequences:** the main session still puts in a corrected number or name by itself. Articles state less, and more exactly.
- **Reconsider if:** the next reviews find as many faults in fixed phrases. The evidence is three articles of one main session, with no article to compare with.
- **Links:** [D16](#d16), [D17](#d17), [D19](#d19); method `revise.md`, `author.md`, `delegate.md`, `briefs/phrase-check.md`.

<a id="d19"></a>
### D19 — Changed phrases are checked before the first review of changes

Decision-ID: DEC-0001/D19 · Code: D-FIX-CHECK, D-FIX-CHECK-RULE

- **Scope:** whether the phrases changed by fixes are looked at before `azvedi review --mode change`.
- **Premises:** fixes bring faults of their own. In four articles without this check the first review of changes gave 2, 4, 1 and 2 major findings. Two trials with it
  gave none about a changed phrase; one major finding was about code. In the second trial the check also found a fault in the code that the full review had missed.
- **Choice:** (a) a rule: once per article, after the fixes of the full review and before the first review of changes, a strong model that wrote neither the text nor the fixes looks
  for counterexamples in the changed statements and at the changed code.
- **Alternatives rejected:** (b) two or three trials more — a firmer ground, but the reviews go on without the check meanwhile; (c) the review of changes alone — the dear
  step then finds the faults of the fixes, and each time costs a round.
- **Consequences:** some 160 thousand tokens per article in the second trial, the second fix included. Six articles of one project, not chosen at random, are a reason and no proof.
- **Reconsider if:** first reviews of changes after the check give major findings about changed phrases again.
- **Links:** [D16](#d16), [D18](#d18); method `revise.md`, `briefs/phrase-check.md`.
