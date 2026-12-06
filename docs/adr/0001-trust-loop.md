# ADR 0001 — The trust loop: digest, stamp gate, review record, editorial restamp, method version

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §6, §7. Blocks are accepted commitments; open questions stay in the design.

The single core value of azvedi is a status that cannot lie: only the tool writes `verified`, and only for the exact
content an independent review saw. Six choices fix what that content is (the digest), when a change may keep its
stamp without a full re-review (the editorial restamp), how a stamp relates to the method it was judged against
(the method version), what the tool demands before it stamps (the stamp gate), what a review run leaves behind for that
gate to read (the review record), and which kinds of review exist for a unit already stamped or partly changed (the
review modes). The measured delta base (design §2) shapes them all: the reference project (`exam_preparing`) has 257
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
  exclusion globs for that unit kind. The stamp records the generation (`d1`) and a basis hash over the
  digest-relevant contract keys (`marker.status` aliases, exclusion globs). The legacy `rev` is reproduced only in the
  M0 baseline, for comparison.
- **Alternatives rejected:** (b) keep the legacy `rev` forever — it ties the hash to a natural-language regex and loses
  block structure; (c) carry both digests — complexity that protects zero documents (Grounds); (d) hash raw bytes
  only — a prose rewrap would become a substantive change needing a full review, which the Markdown normalisation
  exists to avoid.
- **Consequences:** the reference adopts v1 before its first stamp (§15 step 3); baseline outputs must match except
  the digest generation (spec R21); a new or removed file changes the digest; paths are unit-relative, so a move keeps
  the digest but needs an alias-map entry and resolving links; a differing generation or basis derives
  `digest-basis-changed` — the package keeps every shipped generation, so `status` still compares under the recorded
  generation and aliases, and `restamp --basis` rebinds to the current basis without review only when the digest under
  the recorded basis matches; golden digests are pinned in tests; any later normalisation change is a new generation,
  detectable rather than silent.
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

- **Scope:** the binding between a stamp and the version of the method (rubric, checklist) it was reviewed against.
- **Premises:** the method texts ship in the package and change with its versions (design §3, §14); the rubric is the
  same for every goal (§5), so a breaking rubric change affects every stamped unit at once.
- **Choice:** the stamp and the review report record `method_version`; when the installed method is newer and the
  rubric changed in a declared-breaking way, `status` derives `method-changed` as an informational flag. It does not
  revoke `verified`.
- **Alternatives rejected:** (b) no binding — a rubric change would be invisible against existing stamps.
- **Consequences:** the method carries a version and a declared-breaking marker per release; the report header and
  stamp record gain the field; `method-changed` never blocks a plan or a stamp by itself.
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
  stamped digest; (3) independence and contamination meet D05 and [0007 D02](0007-scope-and-review-independence.md#d02);
  (4) `check` was green at the reviewed digest, as recorded in the run; (5) the claim inventory is confirmed complete
  ([0002 D04](0002-evidence.md#d04)) and every outcome-required claim has a row with outcome `supports` — `partial`,
  `contradicts` and `not-opened` never accept; the claim is narrowed and re-reviewed — at a rung and evidence kind its
  claim kind allows, with `access` meeting [0002 D03](0002-evidence.md#d03) and R4 web lines checked online; (6) no
  blocking finding (one the reviewer marks as affecting the outcome or an outcome-required claim) unless `fixed`, and
  every major finding has a disposition `fixed|rejected|deferred` with a reason, written at verifier level by the
  triage step and never by the author engine, `fixed` proven by a later change review; (7) every computed claim has a
  passing E5 rerun in the sandbox, the execution of record; (8) the offline conditions of
  [0002 D01](0002-evidence.md#d01) hold; (9) where the answer is a separate file, the reviewer's own self-check attempt
  is recorded before the reveal; (10) in change modes every tool-computed hunk has a disposition and the impact set was
  in the pack. `verified` is derived from the stamp record plus a digest match, never from the written status line.
- **Alternatives rejected:** (b) the earlier gate (digest match plus presence of rows and dispositions) — a deferred
  blocking finding, a `partial` row or a hand-made report could stamp; (c) the reviewer's verdict decides — a model,
  not the tool, would decide the stamp.
- **Consequences:** `stamp` names the first failing condition and the claim or finding it concerns; only `draft` is
  hand-written — `check` fails a `verified` word with no stamp record and any derived word in a status line, and warns
  when a stamped unit's line still says `verified` after a change; the E5 sandbox runs the
  contract's `[execution]` command on copied inputs with a timeout and a cleared environment, and records command,
  input digests, exit status, output digest and the result against tolerance.
- **Reconsider if:** the pilot shows the predicate refusing sound reviews at a cost above the defects it stops.
- **Links:** design §6, §7, §8; spec [R6](../specs/azvedi.spec.md).

<a id="d05"></a>
### D05 — A driver-written run record and a tool-built review copy

Decision-ID: DEC-0001/D05 · Code: D-REVIEW-RECORD

- **Scope:** what a review run leaves behind, who writes each part, and what the reviewing engine can see.
- **Premises:** the stamp gate (D04) must read facts no model can misreport — engines, independence, what was read; a
  reviewer in a working tree sees prior reports, scratch areas and instruction files.
- **Choice:** a run has two parts. `run.toml` is written only by the driver: run id, mode, unit id, base and reviewed
  digests, pack and checklist digests, method version, author engine and family (from the authoring spend record,
  else the contract's author-level family recorded as `assumed`), reviewer engine and family, independence, session
  id, the adapter's isolation capabilities, the spans served per key, E5 rerun records and contamination
  `no|yes|unknown`. `result.toml` is the reviewer's structured output, validated against the schema: findings,
  sources-checked rows, triage, hunk dispositions, inventory confirmation, the self-check attempt and the
  editorial-class confirmation. `report.md` is rendered from both. `access` per row is derived from the spans the
  driver served, never written by the reviewer. The review copy is built by the tool in a temporary directory from the
  current covered files plus the pack — no git checkout, no prior reports, no scratch, no consumer instruction files
  beyond the materialised method; sources are not in it and are requested as spans through the tool.
- **Alternatives rejected:** (b) one model-written report with a self-reported header — a mistaken or fabricated
  header stamps; (c) a git worktree as the review copy — it carries prior reports, scratch areas and instruction files,
  and cannot show uncommitted edits.
- **Consequences:** `stamp` accepts only a run the driver wrote; contamination is `no` when the adapter's log shows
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
  reviewed by a higher-independence engine, full pack); `editorial` (confirm the class of one diff or a declared batch,
  each bound base→target); `pre-check` (never stamps). A pack for a stamped digest is refused only in `full` or
  `change` mode at the same or lower independence with no new signal. The impact set holds the sections containing
  hunks, claims whose text, row or bound evidence changed, claims whose `depends_on` reaches a changed claim, and the
  outcome, example and self-check sections always; the reviewer may widen it and answers `impact_bounded`, where `no`
  requires a full review.
- **Alternatives rejected:** (b) never re-review a stamped digest — blocks the independence upgrade, evidence-only
  review and the pilot comparison; (c) review only the changed hunks — an edited premise invalidates unchanged
  dependents; (d) a full review for every change — pays a full pass per edit.
- **Consequences:** at stamp the tool stores the normalised covered content as a snapshot addressed by digest
  (consumer state); without the base snapshot change mode is refused and a full review runs; the run records its mode
  (D05) and the stamp gate checks it (D04).
- **Reconsider if:** scoped reviews in the pilot miss defects that full reviews catch.
- **Links:** design §6, §7, §16; spec [R6, R24](../specs/azvedi.spec.md).
