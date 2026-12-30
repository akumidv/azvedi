# Specification — azvedi v1: functional results

> **Stage: accepted.** Design: [azvedi](../design/azvedi.md). Notation: akmon's specification notation —
> `R<n>` SHALL, scenarios GIVEN / WHEN / THEN, each with its test (`unit`, `conf`, `live`). A ground in a marker names
> the decision code it rests on (accepted in [docs/adr/](../adr/README.md) unless the design still lists it as open),
> or the design section where no decision code applies. The marker's last field names the plan's athlos; a requirement
> with several athlos tags every scenario with its own (`· A17.<n>` after the test). Test paths are the
> planned homes; a test exists once its step is built. `live M<n>` refers to the measurements of the M0 pilot, recorded
> in the consumer.
> `tests/parity/` holds synthetic fixtures shaped like the reference (its layouts, markers and status words); the same
> tests run owner-side against the baseline captured in the reference, which stays there (D-PILOT).

## Contract and units

### R1 — The contract is parsed, versioned and validated · ADDED (azvedi §5, §14) · A17.2

The contract parser SHALL read `study.toml` with the standard library only, apply package defaults, refuse an unknown
`schema`, and report every invalid field with its key path and value; every machine record SHALL be validated against
its schema shipped in `templates/schemas/`, which, accepted by the owner, owns the record's field set; a value outside
a closed enumeration of design §5 ("Machine records") SHALL fail validation; and `study.toml` SHALL be written only by
`migrate --apply`.

- **R1.1 — Minimal contract.** GIVEN a `study.toml` with only `schema`, `goal.kind` and `language.texts` · WHEN it is
  parsed · THEN the result carries package defaults for every other section. Test:
  `unit tests/contract/test_contract.py::test_minimal_contract_defaults`.
- **R1.2 — Unknown schema.** GIVEN `schema = 99` · WHEN it is parsed · THEN parsing fails naming `schema` and `99`.
  Test: `unit tests/contract/test_contract.py::test_unknown_schema_refused`.
- **R1.3 — Invalid field.** GIVEN `goal.kind = "vacation"` · WHEN it is parsed · THEN the error names `goal.kind`, the
  value and the allowed set `learn|exam|interview|field-entry`. Test:
  `unit tests/contract/test_contract.py::test_invalid_goal_kind`.
- **R1.4 — Migration.** GIVEN a contract at schema N-1 and a registered migration · WHEN `azvedi migrate` runs, then
  `azvedi migrate --apply` · THEN the first prints the migration diff and leaves `study.toml` unchanged, and the second
  writes a contract that parses at schema N. Test:
  `unit tests/contract/test_migrations.py::test_schema_migration_applied`.
- **R1.5 — Machine record off schema.** GIVEN a run record missing a field its schema in `templates/schemas/` requires ·
  WHEN it is validated · THEN validation fails naming the record, the field and the schema file, using the standard
  library only. Test: `unit tests/contract/test_schemas.py::test_record_missing_field_refused`.
- **R1.6 — A schema per record.** GIVEN the package · WHEN `templates/schemas/` is listed · THEN it holds a schema for
  `study.toml`, `.azvedi.toml`, the skeleton's claim block, quote and TOC cards, the review run and result,
  `outline.toml` and its acceptance record, and the learner state. Test:
  `unit tests/contract/test_schemas.py::test_schema_for_every_record`.
- **R1.7 — Contract additions default.** GIVEN a minimal contract · WHEN it is parsed · THEN `[render].slug` is
  `github` and the card window is 20 lines. Test: `unit tests/contract/test_contract.py::test_additions_defaults`.
- **R1.8 — Value outside a closed set.** GIVEN a result record whose finding severity is `critical` · WHEN it is
  validated · THEN validation fails naming the record, the field, the value and the allowed set
  `blocking|major|minor`. Test: `unit tests/contract/test_schemas.py::test_closed_enumeration_enforced`.

### R2 — Parsed tokens are language-neutral · ADDED (azvedi §4) · A17.2

Every token a tool parses or emits for machine use SHALL be a canonical ASCII id; surface text SHALL come only from the
catalogue selected by `[language].texts`, catalogues SHALL never be mixed, and a label missing from the selected
catalogue SHALL fail `check` without falling back to a built-in material language, the shipped English catalogue
included.

- **R2.1 — Aliases.** GIVEN `marker.prerequisites` aliased to `Prerequisites:` and `Пререквизиты:` · WHEN two units use
  one alias each · THEN both are parsed as the same marker id. Test:
  `unit tests/contract/test_markers.py::test_marker_aliases_equivalent`.
- **R2.2 — Status words in any language.** GIVEN a contract mapping `draft` to a non-Latin word · WHEN `status` runs ·
  THEN units carrying that word are `draft` and output ids are ASCII. Test:
  `unit tests/status/test_status.py::test_status_words_from_catalogue`.
- **R2.3 — Missing label.** GIVEN a catalogue without `label.corroborated` and an article that needs it · WHEN `check`
  runs · THEN it fails naming the label id and the file. Test:
  `unit tests/checks/test_labels.py::test_missing_label_fails_without_fallback`.
- **R2.4 — Selected catalogue, never mixed.** GIVEN `language.texts = "ru"`, a Russian catalogue without
  `label.unresolved`, the shipped English catalogue that has it, and an article that needs it · WHEN `check` runs ·
  THEN it fails naming the label id, the selected catalogue and the file. Test:
  `unit tests/checks/test_labels.py::test_selected_catalogue_never_mixed`.

### R3 — Units are discovered from declared patterns · ADDED (azvedi §5, D-UNIT-PATHS) · A17.2

Unit discovery SHALL be driven only by the contract's patterns, kinds and exclusions, SHALL give every unit its POSIX
path relative to the project root as id — NFC-normalised, any script, compared after NFC without case folding — and
SHALL be the single discovery used by status, review, graph, plans and reader.

- **R3.1 — Reference layouts as data.** GIVEN the reference contract fixture · WHEN discovery runs on the baseline tree
  · THEN it yields exactly the baseline's 257 units, 111 sections and 10 themes. Test:
  `conf tests/parity/test_reference_baseline.py::test_unit_discovery_matches_baseline`.
- **R3.2 — One discovery.** GIVEN a fixture tree · WHEN `status`, `graph` and `plan` list units · THEN the three id sets
  are equal. Test: `unit tests/contract/test_discovery.py::test_single_discovery_shared`.
- **R3.3 — Alias keeps history.** GIVEN a unit moved with an alias entry · WHEN the plan and learner state are read ·
  THEN the moved unit keeps its history under the new id. Test:
  `unit tests/contract/test_discovery.py::test_alias_preserves_history`.
- **R3.4 — Unicode unit path.** GIVEN a unit folder named in Cyrillic and stored in NFD on disk · WHEN discovered · THEN
  its id is the NFC form of its root-relative POSIX path, and a declaration naming the NFC spelling resolves to it.
  Test: `unit tests/contract/test_discovery.py::test_unicode_path_nfc_id`.
- **R3.5 — Case is significant.** GIVEN a prerequisite declaration naming an existing unit id in different letter case ·
  WHEN it is resolved · THEN it does not resolve to that unit. Test:
  `unit tests/contract/test_discovery.py::test_unit_id_case_significant`.

## Digest, status and stamp

### R4 — Digest v1 is deterministic and structure-preserving · ADDED (D-DIGEST (a), amended) · A17.3

The digest SHALL be sha256 over the canonical encoding of the unit's covered files — every file under the unit folder
minus the contract's exclusion globs for its unit kind and minus the subtrees of descendant units that discovery
found, sorted by NFC unit-relative POSIX path in code-point order,
each record the 8-byte big-endian length of the UTF-8 path, the path, the 8-byte length of the content and the
content. Content SHALL be UTF-8, NFC, BOM removed, with LF line endings; Markdown SHALL keep its block structure,
collapse intra-paragraph whitespace runs to one space outside inline code spans, keep a hard line break as one
canonical marker and keep fenced code exactly; code and data SHALL keep their exact bytes after LF; binary files SHALL
be hashed raw. Only the single status line found through `marker.status` and blocks between
`<!-- azvedi:generated -->` and `<!-- /azvedi:generated -->` markers SHALL be removed. The stamp SHALL record the generation `d1` and a basis hash over
the digest-relevant contract keys.

- **R4.1 — Golden values.** GIVEN the fixture units, including a binary companion and a non-ASCII path · WHEN digested ·
  THEN each digest equals its pinned golden value. Test: `unit tests/status/test_digest.py::test_golden_digests`.
- **R4.2 — Rewrap is neutral.** GIVEN a paragraph re-wrapped · WHEN digested · THEN the digest is unchanged. Test:
  `unit tests/status/test_digest.py::test_rewrap_neutral`.
- **R4.3 — Heading to text changes it.** GIVEN a heading turned into plain text · WHEN digested · THEN the digest
  differs. Test: `unit tests/status/test_digest.py::test_heading_demotion_changes_digest`.
- **R4.4 — Code indentation changes it.** GIVEN code with one indentation level changed · WHEN digested · THEN the
  digest differs. Test: `unit tests/status/test_digest.py::test_code_indentation_significant`.
- **R4.5 — Status translation is neutral.** GIVEN the same unit with the status word in two catalogue languages · WHEN
  digested · THEN both digests are equal. Test: `unit tests/status/test_digest.py::test_status_line_language_neutral`.
- **R4.6 — Trailing whitespace in code.** GIVEN a code file with trailing spaces added to one line · WHEN digested ·
  THEN the digest differs. Test: `unit tests/status/test_digest.py::test_code_trailing_whitespace_significant`.
- **R4.7 — Hard line break.** GIVEN one paragraph line ending in two spaces, the same ending in a backslash, and the
  same with neither · WHEN digested · THEN the first two digests are equal and differ from the third. Test:
  `unit tests/status/test_digest.py::test_hard_break_canonical_marker`.
- **R4.8 — Inline code.** GIVEN two spaces reduced to one inside an inline code span, and separately outside it · WHEN
  digested · THEN the first change alters the digest and the second does not. Test:
  `unit tests/status/test_digest.py::test_inline_code_whitespace_kept`.
- **R4.9 — Covered set.** GIVEN a stamped unit · WHEN a new file is added under the unit folder outside the exclusion
  globs, and separately a file matching them · THEN the first changes the digest and `status` reports
  `changed-after-review`, and the second leaves both unchanged. Test:
  `unit tests/status/test_digest.py::test_new_companion_changes_digest`.
- **R4.10 — Move.** GIVEN a stamped unit folder moved with every link resolving · WHEN `status` runs · THEN the digest
  is unchanged and the unit is still `verified`, with or without an alias-map entry. Test:
  `unit tests/status/test_digest.py::test_move_keeps_digest`.

### R5 — Status is derived, never typed · ADDED (azvedi §6, D-STAMP-GATE, D-FRESHNESS) · A17.3, A17.6

`status` SHALL report for every unit, section and theme one of `draft`, `verified`, `changed-after-review`,
`evidence-changed`, `evidence-stale`, `digest-basis-changed`, with `method-changed` as an informational flag; SHALL
derive `verified` only from the stamp record plus a digest match; SHALL derive a section's or theme's state from its
own digest — over its own files only, the subtrees of descendant units excluded — and its children's states; SHALL
write derived states only into generated blocks, never into a status line; SHALL list the units stamped
`same-family-clean` under `--independence`; SHALL warn about a stamped unit with a broken outbound cross-unit
reference, naming the unit and the reference, while its status stays `verified`; and `check` SHALL fail a status line
carrying `verified` with no stamp record for the unit, or carrying a derived word, and SHALL warn, naming the derived
state, when a stamped unit's line says `verified` but its derived state is no longer `verified`.

- **R5.1 — Edit after stamp.** GIVEN a stamped unit · WHEN one claim sentence changes · THEN `status` reports
  `changed-after-review`. Test: `unit tests/status/test_status.py::test_edit_after_stamp_derived` · A17.3.
- **R5.2 — Evidence moved.** GIVEN a stamped unit whose bound source version changes in the manifest · WHEN `status`
  runs · THEN it reports `evidence-changed` naming the claim and key. Test:
  `unit tests/status/test_status.py::test_evidence_change_same_digest` · A17.3.
- **R5.3 — Aggregation.** GIVEN a section with its own stamp and one child in `draft` · WHEN `status` runs · THEN the
  section is not `verified` and reports `children 5/6`. Test:
  `unit tests/status/test_status.py::test_section_requires_all_children` · A17.3.
- **R5.4 — Generated tables.** GIVEN progress tables in generated blocks out of date · WHEN `status --update-tables`
  runs · THEN only the generated blocks change and no status line is written. Test:
  `unit tests/status/test_tables.py::test_tables_generated_only` · A17.3.
- **R5.5 — Basis changed.** GIVEN a unit stamped under generation `d1` · WHEN the contract's `marker.status` aliases
  change · THEN `status` reports `digest-basis-changed` and still compares the digest under the recorded basis. Test:
  `unit tests/status/test_status.py::test_digest_basis_changed` · A17.3.
- **R5.6 — Typed `verified`.** GIVEN an article whose status line carries the word for `verified` and no stamp record ·
  WHEN `status` and `check` run · THEN `status` reports `draft` and `check` fails naming the file and the written word.
  Test: `unit tests/status/test_status.py::test_typed_verified_without_stamp` · A17.3.
- **R5.7 — Derived word written.** GIVEN a status line carrying the word for `changed-after-review` · WHEN `check` runs
  · THEN it fails naming the file. Test:
  `unit tests/status/test_status.py::test_derived_word_in_status_line_fails` · A17.3.
- **R5.8 — Independence listing.** GIVEN two stamped units, one stamped `same-family-clean` · WHEN
  `status --independence` runs · THEN only that unit is listed. Test:
  `unit tests/status/test_status.py::test_independence_lists_same_family_clean` · A17.3.
- **R5.9 — Edited after stamp, line unchanged.** GIVEN a stamped unit edited afterwards whose status line still says
  `verified` · WHEN `check` runs · THEN it warns naming `changed-after-review` and does not fail. Test:
  `unit tests/status/test_status.py::test_stale_verified_line_warns` · A17.3.
- **R5.10 — Section digest over its own files.** GIVEN a stamped section with a stamped child unit in its subtree ·
  WHEN only the child's article changes · THEN the section's own digest is unchanged, the child is
  `changed-after-review`, and the section is not `verified` only through aggregation (R5.3). Test:
  `unit tests/status/test_digest.py::test_section_digest_excludes_descendant_units` · A17.3.
- **R5.11 — Broken outbound reference.** GIVEN a stamped unit linking to a heading anchor in another unit · WHEN that
  heading changes · THEN `status` still reports the unit `verified` and warns naming the unit and the broken reference,
  and `check` fails. Test: `unit tests/status/test_status.py::test_broken_outbound_reference_warns` · A17.6.

### R6 — Only the tool stamps, through one eligibility predicate · ADDED (azvedi §6, D-STAMP-GATE) · A17.3, A17.18

`stamp` and `restamp` SHALL apply one eligibility predicate and name the condition that fails: (1) a run written by
the driver (R30) in a stamp-eligible mode (never `pre-check`); (2) the reviewed digest equals the current one, and in
the evidence and editorial modes the base digest equals the stamped one, while a change run continues a chain of runs
(D-CHANGE-BASE, below) — for an editorial batch, for every
`(unit id, base, target)` element of the run; (3) independence and contamination meet R12 and R33; (4) `check` was
green at the reviewed digest, including the rubric parts (R13) and the labels each accepted row requires
(`label.corroborated` for R4, `label.unresolved` for R5); (5) the reviewer confirmed the claim inventory complete
(R29); every outcome-required claim has a row with outcome `supports` at a rung and evidence kind its claim kind
allows, with `access` meeting D-CARDS, and R4 `web:` lines checked online — `partial`, `contradicts` and `not-opened`
never accept: the claim is narrowed and re-reviewed; (6) no blocking finding (one the reviewer marks as affecting the
outcome or an outcome-required claim) is open — it is `fixed`, proven by a later change review; every major finding
has a disposition `fixed|rejected|deferred` with a reason, written by the verifier-level triage and never by the
author engine; (7) every claim planned at E5 has a passing rerun record (R31), the execution of record; (8) the offline
conditions (R11) hold; (9) no answer-bearing file was in the review copy, and where the unit has one, the driver's log
shows the reviewer's attempt recorded before the answer was served (R12); (10) in a change mode, every tool-computed
hunk has a disposition, the impact set was in the pack and the reviewer answered `impact_bounded = yes`.
A chain SHALL start with a `full` run or a stamped one, and each change run's base digest SHALL equal the digest reviewed
by the run before it. Conditions 1, 3, 4, 9 and 10 SHALL hold for every run of the chain, whose independence is the lowest
in it; conditions 5 to 8 are judged on the whole: a claim takes its row and rerun from the latest run that has one, but a
claim in the impact set of a run takes no row from before that run. `fixed` is proven only by a later run of the chain
that says so: a change run SHALL give the reviewer every unsettled earlier finding under an id of its own, and the reviewer
answers `resolved`, `open` or `obsolete` (what it speaks of is gone). Silence proves nothing. The latest disposition of an
earlier finding counts, and a blocking one is settled only by `resolved` or `obsolete`.
A stamp in the data file counts only when the chain starts with it: a later `full` run stands on its own. An earlier run
without an attempt meets condition 9 when the unit had no answer file then.
`coverage_confirmed` SHALL be reported, not gated. `stamp` SHALL record date, unit id, generation, digest,
basis hash, covered paths, run id, pack digest, independence, author and reviewer engine and family, base digest,
evidence ids per claim and method version; every run SHALL store the normalised covered content it reviewed as a
snapshot. The record is the review file beside the article (R41); `stamp`
then writes the status line with the date, the reviewer engine and the first 12 digits of the digest. A status line with
no review file, or whose digits differ from the recorded digest, is no stamp.

- **R6.1 — Digest mismatch.** GIVEN a run for digest X and a unit at Y · WHEN `stamp` runs · THEN it refuses naming X
  and Y. Test: `unit tests/review/test_stamp.py::test_refuse_on_digest_mismatch` · A17.3.
- **R6.2 — Untriaged major.** GIVEN a run with a major finding and no disposition · WHEN `stamp` runs · THEN it
  refuses naming the finding. Test: `unit tests/review/test_stamp.py::test_refuse_untriaged_major` · A17.3.
- **R6.3 — Hunk dispositions.** GIVEN a change run whose tool-computed hunks include one without a disposition · WHEN
  `stamp` runs · THEN it refuses naming the hunk. Test:
  `unit tests/review/test_stamp.py::test_refuse_hunk_without_disposition` · A17.5.
- **R6.4 — Record fields.** GIVEN an accepted run · WHEN `stamp` runs · THEN the stamp record carries every listed
  field, including run id, pack digest, basis hash, independence and both engines and families, and the snapshot
  addressed by the digest is stored. Test: `unit tests/review/test_stamp.py::test_stamp_record_complete` · A17.3.
- **R6.5 — Solution edit reopens its unit.** GIVEN a stamped unit · WHEN only its `solution` file changes · THEN the
  unit is `changed-after-review`, and a linked independent unit keeps its stamp. Test:
  `unit tests/status/test_status.py::test_companion_edit_scope` · A17.3.
- **R6.6 — Deferred blocking finding.** GIVEN a run whose blocking finding is `deferred` · WHEN `stamp` runs · THEN it
  refuses naming the finding. Test: `unit tests/review/test_stamp.py::test_refuse_deferred_blocking_finding` · A17.3.
- **R6.7 — Partial row.** GIVEN an outcome-required claim whose only row has outcome `partial` · WHEN `stamp` runs ·
  THEN it refuses naming the claim. Test: `unit tests/review/test_stamp.py::test_refuse_partial_row` · A17.3.
- **R6.8 — Inventory not confirmed.** GIVEN a run whose result lacks `inventory_complete = true` · WHEN `stamp` runs ·
  THEN it refuses naming the condition. Test: `unit tests/review/test_stamp.py::test_refuse_unconfirmed_inventory` ·
  A17.3.
- **R6.9 — Author-written disposition.** GIVEN a major finding whose disposition was written by the author-level
  engine · WHEN `stamp` runs · THEN it refuses naming the finding. Test:
  `unit tests/review/test_stamp.py::test_refuse_author_written_disposition` · A17.3.
- **R6.10 — Self-check attempt missing.** GIVEN a unit with a separate `solution.md` and a run with no reviewer attempt
  recorded before the reveal · WHEN `stamp` runs · THEN it refuses naming the condition. Test:
  `unit tests/review/test_stamp.py::test_refuse_missing_self_check_attempt` · A17.3.
- **R6.11 — Hand-made report.** GIVEN a `report.md` and a `result.toml` with no driver-written `run.toml` · WHEN `stamp`
  runs · THEN it refuses: the run is not the driver's. Test:
  `unit tests/review/test_stamp.py::test_refuse_report_without_driver_run` · A17.3.
- **R6.12 — Check red at review.** GIVEN a run that records a failed `check` at the reviewed digest · WHEN `stamp` runs
  · THEN it refuses naming the condition. Test: `unit tests/review/test_stamp.py::test_refuse_check_red_at_review` ·
  A17.3.
- **R6.13 — Impact not bounded.** GIVEN a change run whose result answers `impact_bounded = no` · WHEN `stamp` runs ·
  THEN it refuses and names a `full` review as required. Test:
  `unit tests/review/test_stamp.py::test_refuse_unbounded_impact` · A17.5.
- **R6.14 — Editorial batch element off base.** GIVEN an editorial run whose `run.toml` lists two
  `(unit id, base, target)` elements, and one unit whose stamped digest differs from its element's base · WHEN
  `restamp --editorial` runs · THEN it refuses only that unit, naming condition 2 and both digests, and rebinds the
  other. Test: `unit tests/review/test_stamp.py::test_editorial_batch_refuses_off_base_element_only` · A17.18.
- **R6.15 — Missing rubric part.** GIVEN a run whose recorded `check` result fails on a missing required rubric part ·
  WHEN `stamp` runs · THEN it refuses naming condition 4 and the part's marker id. Test:
  `unit tests/review/test_stamp.py::test_refuse_missing_rubric_part` · A17.3.
- **R6.16 — Answer in the copy.** GIVEN a run whose review copy held a file matching the contract's `answers` globs ·
  WHEN `stamp` runs · THEN it refuses naming condition 9 and the file. Test:
  `unit tests/review/test_stamp.py::test_refuse_answer_file_in_copy` · A17.3.
- **R6.17 — Reveal before attempt.** GIVEN a run whose driver log records the answer reveal before the reviewer's
  attempt · WHEN `stamp` runs · THEN it refuses naming condition 9. Test:
  `unit tests/review/test_stamp.py::test_refuse_reveal_before_attempt` · A17.3.
- **R6.18 — Chain before the first stamp.** GIVEN an unstamped unit, a `full` run at digest X with a major finding marked
  `fixed` and a change run from X to the current digest Y that does not report it · WHEN `stamp` runs · THEN it stamps Y.
  Test: `unit tests/review/test_stamp.py::test_stamp_rests_on_a_chain_of_runs` · A17.5.
- **R6.19 — Broken chain.** GIVEN a change run whose base digest no earlier run of the unit reviewed · WHEN `stamp` runs ·
  THEN it refuses naming condition 2 and the base digest. Test:
  `unit tests/review/test_stamp.py::test_refuse_broken_chain` · A17.5.
- **R6.20 — Independence of a chain.** GIVEN a `cross-family` full run followed by a `same-family-clean` change run ·
  WHEN `stamp` runs · THEN the stamp records `same-family-clean`. Test:
  `unit tests/review/test_stamp.py::test_chain_takes_lowest_independence` · A17.5.
- **R6.21 — Silence about a fixed finding.** GIVEN a major finding marked `fixed` and a change run whose result has no
  answer on it, and separately one that answers `open` · WHEN `stamp` runs · THEN both are refused naming the finding and
  the run that made it. Test: `unit tests/review/test_stamp.py::test_fixed_finding_needs_an_answer` · A17.5.
- **R6.22 — Affected claim without a new row.** GIVEN a change run whose impact set holds a required claim and whose result
  has no row for it, while the run before has one · WHEN `stamp` runs · THEN it refuses naming the claim; an unaffected
  claim keeps its earlier row. Test: `unit tests/review/test_stamp.py::test_affected_claim_needs_a_new_row` · A17.5.
- **R6.23 — Late major finding.** GIVEN a chain whose latest run is of the last round or later, and a major, not blocking finding that the
  triage `deferred` with a reason · WHEN the line it names stood in the text an earlier run reviewed · THEN `stamp` lets it pass and keeps
  it; in an earlier round, on new text, without a line or without a reason it refuses, naming the finding and what is
  missing. Test: `unit tests/review/test_stamp.py::test_late_major_finding_may_be_deferred`.

### R7 — Editorial and basis restamps are bounded · ADDED (D-EDITORIAL (a), D-DIGEST (a), amended) · A17.3, A17.18

`restamp --editorial` SHALL bind a new digest only when a driver-written `editorial` run from an independent reviewer
confirms the class of the diff — a declared batch across units listed in `run.toml` as `(unit id, base digest, target
digest)` elements, rebinding only the units whose element passes — SHALL record the reason, and SHALL
treat a rename as editorial only when contents are identical and every link resolves; `restamp --basis` SHALL rebind
to the current digest basis without a review only when the digest under the recorded basis matches the stamp; a change
confined to removed content (the status line, generated blocks) SHALL keep the stamp without a restamp.

- **R7.1 — No confirmation.** GIVEN a typo fix and no confirming run · WHEN `restamp --editorial` runs · THEN it
  refuses. Test: `unit tests/review/test_restamp.py::test_editorial_requires_confirmation` · A17.3.
- **R7.2 — Rename with broken link.** GIVEN a renamed companion leaving one link unresolved · WHEN classified · THEN the
  rename is not editorial. Test: `unit tests/review/test_restamp.py::test_rename_with_broken_link_substantive` · A17.3.
- **R7.3 — Generated block only.** GIVEN a change only inside a `<!-- azvedi:generated -->` block · WHEN `status` runs ·
  THEN the stamp stays valid without a restamp. Test:
  `unit tests/status/test_status.py::test_generated_block_change_keeps_stamp` · A17.3.
- **R7.4 — Basis rebind.** GIVEN `digest-basis-changed` and a digest under the recorded basis equal to the stamped one ·
  WHEN `restamp --basis` runs · THEN the stamp is rebound to the current basis with no review. Test:
  `unit tests/review/test_restamp.py::test_restamp_basis_rebinds` · A17.3.
- **R7.5 — Basis rebind refused.** GIVEN `digest-basis-changed` and content changed since the stamp · WHEN
  `restamp --basis` runs · THEN it refuses naming both digests. Test:
  `unit tests/review/test_restamp.py::test_restamp_basis_refused_on_content_change` · A17.3.
- **R7.6 — Batch bound per diff.** GIVEN an editorial run whose `run.toml` lists two `(unit id, base, target)`
  elements, and a unit whose current digest is not its element's target · WHEN `restamp --editorial` runs · THEN it
  refuses naming that unit and rebinds the unit whose element passes. Test:
  `unit tests/review/test_restamp.py::test_editorial_batch_bound_per_diff` · A17.18.

## Evidence and sources

### R8 — One source-key grammar · ADDED (azvedi §8) · A17.4

The package SHALL hold exactly one key grammar (`doi`, `arxiv`, `ssrn`, `git`, `web`, `lib`, `wiki`) used by checks,
review, metrics and the reader, and `check` SHALL reject a malformed key, a `git:` key without a commit and a
non-numeric `wiki:` key.

- **R8.1 — Malformed.** GIVEN `doi:abc` and `git:org/repo` without a commit · WHEN `check` runs · THEN both are reported
  with file and line. Test: `unit tests/sources/test_grammar.py::test_malformed_keys_reported`.
- **R8.2 — Single grammar.** GIVEN the package source · WHEN the grammar module is imported by checks, review,
  metrics and the reader · THEN they share the same object. Test:
  `unit tests/sources/test_grammar.py::test_one_grammar_shared`.
- **R8.3 — Reference parity.** GIVEN the baseline tree · WHEN `sources check` runs · THEN its key set equals the
  baseline's. Test: `conf tests/parity/test_reference_baseline.py::test_source_keys_match_baseline`.

### R9 — Manifest rows prove identity · ADDED (azvedi §8) · A17.4

`sources verify` SHALL fail a manifest row missing a required field, an `origin=mirror` row without a different source
host, a sha256 or size mismatch, and an R1/R2 row without `identity`; on a machine without the private corpus it SHALL
report `lib:`/`wiki:` keys as skipped.

- **R9.1 — Mirror without identity.** GIVEN a mirror row with no `identity` · WHEN `sources verify` runs · THEN it fails
  naming the key. Test: `unit tests/sources/test_manifest.py::test_mirror_requires_identity`.
- **R9.2 — Hash mismatch.** GIVEN a cached copy whose bytes changed · WHEN `sources verify` runs · THEN it fails naming
  key, expected and actual sha256. Test: `unit tests/sources/test_manifest.py::test_sha_mismatch`.
- **R9.3 — Corpus absent.** GIVEN no corpus path configured · WHEN `check` runs · THEN `lib:` keys are `skipped`, not
  failed. Test: `unit tests/sources/test_manifest.py::test_private_corpus_skipped`.
- **R9.4 — Address status.** GIVEN resolver responses 403 and 404 · WHEN availability is recorded · THEN they map to
  `bot-filtered` and `dead`. Test: `unit tests/sources/test_resolve.py::test_address_status_mapping`.
- **R9.5 — Mirror on the original's host.** GIVEN an `origin=mirror` row whose source host equals the original's · WHEN
  `sources verify` runs · THEN it fails naming the key and the host. Test:
  `unit tests/sources/test_manifest.py::test_mirror_requires_other_host`.
- **R9.6 — Size mismatch.** GIVEN a cached copy whose byte count differs from the row's `bytes` · WHEN `sources verify`
  runs · THEN it fails naming key, expected and actual size. Test:
  `unit tests/sources/test_manifest.py::test_size_mismatch`.

### R10 — Evidence gate by claim kind and rung · ADDED (D-CORROBORATE (a), azvedi §8) · A17.4

`stamp` SHALL refuse when an outcome-required claim has no sources-checked row, only `not-opened` rows, only idea-only
keys, an R4 row for a claim kind outside the contract's corroboration set, or fewer than N distinct `line` ids for R4;
it SHALL bind accepted evidence by full sha256 ids (`key@version#sha256`, R0 `web:` as `key@retrieved#sha256`, one per
R4 line), `sha8` being display only.

- **R10.1 — Idea-only.** GIVEN a claim supported by three blog keys of class idea-only · WHEN `stamp` runs · THEN it
  refuses. Test: `unit tests/review/test_evidence_gate.py::test_idea_only_never_counts`.
- **R10.2 — Formula by corroboration.** GIVEN a formula claim at R4 · WHEN `stamp` runs · THEN it refuses naming the
  claim kind. Test: `unit tests/review/test_evidence_gate.py::test_formula_not_corroborable`.
- **R10.3 — Copies are one line.** GIVEN a definition with two rows sharing one `line` id and N = 2 · WHEN `stamp` runs
  · THEN it refuses. Test: `unit tests/review/test_evidence_gate.py::test_shared_line_counts_once`.
- **R10.4 — Valid corroboration.** GIVEN a definition with two independent secondary lines · WHEN `stamp` runs · THEN
  the evidence condition accepts, and the article's `label.corroborated` is enforced through gate condition 4 (`check`
  green at the reviewed digest), so an article without it is refused naming that condition. Test:
  `unit tests/review/test_evidence_gate.py::test_definition_corroborated`.
- **R10.5 — Reproduction tolerance.** GIVEN a computed output value outside the tolerance its `[[execution]]` record
  declares for that output on rerun · WHEN `stamp` runs · THEN it refuses naming the claim, the output and both values.
  Test:
  `unit tests/review/test_evidence_gate.py::test_reproduction_out_of_tolerance`.
- **R10.6 — Full sha256 binding.** GIVEN an accepted R4 claim with two lines and an R0 `web:` claim · WHEN stamped ·
  THEN the record binds one id per line and `key@retrieved#sha256` for the web claim, each with a 64-hex sha256. Test:
  `unit tests/review/test_evidence_gate.py::test_bound_ids_full_sha256`.
- **R10.7 — Short hash refused.** GIVEN a row whose sha256 is an 8-hex display prefix · WHEN `stamp` runs · THEN it
  refuses naming the row. Test: `unit tests/review/test_evidence_gate.py::test_short_hash_refused`.

### R11 — Offline review by per-claim access · ADDED (D-OFFLINE (a), D-FRESHNESS) · A17.5

`stamp` SHALL accept a run with `network: no` exactly when the six offline conditions of the design (§8) are
machine-verifiable, and otherwise SHALL name the failing condition and key.

- **R11.1 — Local evidence suffices.** GIVEN every outcome-required claim at R0–R4 with evidence the driver served from
  local copies whose sha256 it re-verified, identities pre-established and no R4 `web:` line · WHEN `stamp` runs on an
  offline run · THEN it accepts. Test: `unit tests/review/test_offline.py::test_offline_accepted_with_local_evidence`.
- **R11.2 — Time-sensitive claim.** GIVEN a claim with `time_sensitive = true` in the inventory whose key's refresh
  cadence has elapsed · WHEN `stamp` runs offline · THEN it refuses naming the claim. Test:
  `unit tests/review/test_offline.py::test_time_sensitive_refused_offline`.
- **R11.3 — Unverified identity.** GIVEN a local copy with no prior identity record · WHEN `stamp` runs offline · THEN
  it refuses naming the key. Test: `unit tests/review/test_offline.py::test_identity_needed_offline`.
- **R11.4 — Execution of record.** GIVEN a computed claim with no passing E5 rerun record in the run · WHEN `stamp` runs
  offline · THEN it refuses naming the claim. Test:
  `unit tests/review/test_offline.py::test_rerun_record_needed_offline`.

## Review

### R12 — Independent, isolated review · ADDED (azvedi §7, ADR 0007 D02, D-REVIEW-RECORD) · A17.5

`review` SHALL choose an engine from the contract's ladder in the order of independence (`cross-family`, then
`same-family-clean` only when no verifier-level engine of another family is declared), run it read-only on a review
copy the tool builds in a temporary directory from the current covered files and the pack — no git checkout, source
copy, prior report, scratch area or consumer instruction file beyond the materialised method — and keep answer-bearing
files (the contract's `answers` globs) out of the copy: the driver SHALL record the reviewer's attempt submitted through
`pack attempt` with its digest, serve the answers through `pack reveal` only after it, logged in order, and refuse a
reveal before the attempt. It SHALL record contamination as `no` when the adapter's read log shows reads only
inside the copy, `yes` on a forbidden read and `unknown` when the adapter keeps no read log. `stamp` SHALL refuse a
`yes` run, refuse an `unknown` run at `same-family-clean` and record `unknown` at `cross-family`, and SHALL never
accept a `pre-check` run or a run inside the author's context.

- **R12.1 — Family.** GIVEN author family X and ladder `[X, Y]` · WHEN `review` runs · THEN engine family Y is used.
  Test: `unit tests/review/test_driver.py::test_cross_family_engine_selected`.
- **R12.2 — Contamination.** GIVEN an engine log showing a read of a prior report · WHEN the run is ingested · THEN
  `contaminated = yes` and `stamp` refuses. Test: `unit tests/review/test_driver.py::test_contamination_detected`.
- **R12.3 — Blind self-check.** GIVEN a unit with `solution.md` matching the contract's `answers` globs · WHEN the
  review copy and the first-pass pack are built, and `pack reveal` is requested before `pack attempt` · THEN neither the
  copy nor the pack contains the solution, and the reveal is refused naming the run. Test:
  `unit tests/review/test_driver.py::test_answers_withheld_until_attempt`.
- **R12.4 — Pre-check never stamps.** GIVEN a `pre-check` run · WHEN `stamp` runs · THEN it refuses. Test:
  `unit tests/review/test_stamp.py::test_precheck_cannot_stamp`.
- **R12.5 — No model names in the method.** GIVEN the package's method and template texts · WHEN scanned · THEN no
  concrete model name appears. Test: `unit tests/method/test_method_texts.py::test_no_model_names`.
- **R12.6 — Same-family fallback.** GIVEN a contract whose only verifier engines are of the author's family · WHEN
  `review` runs · THEN it runs in a fresh process with only the review pack and the adversarial checklist, the run
  records `independence = same-family-clean`, and `stamp` accepts it. Test:
  `conf tests/review/test_driver.py::test_same_family_clean_fallback`.
- **R12.7 — Same context is not a review.** GIVEN a run whose engine log shows the author's session or transcript · WHEN
  it is ingested · THEN `stamp` refuses. Test: `unit tests/review/test_driver.py::test_author_context_is_not_review`.
- **R12.8 — Unknown contamination, same family.** GIVEN an adapter without a read log and a `same-family-clean` run ·
  WHEN `stamp` runs · THEN it refuses naming `contaminated = unknown`. Test:
  `unit tests/review/test_driver.py::test_unknown_contamination_refuses_same_family`.
- **R12.9 — Unknown contamination, cross family.** GIVEN an adapter without a read log and a `cross-family` run that
  meets every other condition · WHEN `stamp` runs · THEN it accepts and the stamp record carries
  `contaminated = unknown`. Test: `unit tests/review/test_driver.py::test_unknown_contamination_recorded_cross_family`.
- **R12.10 — Review copy.** GIVEN a unit with a prior report, scratch notes and cached source copies in the consumer
  tree · WHEN the review copy is built · THEN it holds only the current covered files, including uncommitted edits, and
  the pack. Test: `unit tests/review/test_driver.py::test_review_copy_contents`.
- **R12.11 — A failed engine is not replaced.** GIVEN two engines able to review and the chosen one failing for another reason than access (R46), whether named
  with `--engine` or chosen by the driver · WHEN `review` runs · THEN it stops with the engine's reason, the other engine
  is not started, and no run, report or change of the unit is written. Test:
  `unit tests/review/test_driver.py::test_failed_engine_is_not_replaced`.
- **R12.13 — Level of an engine.** GIVEN engines of another family without `level`, with `worker` and with `verifier` · WHEN
  `review` runs without `--engine` · THEN the verifier-level one is used; an engine without a level is refused before any
  model call, with the line to add to `study.toml`; a worker-level one runs only when named. Test:
  `unit tests/review/test_driver.py::test_engine_level_decides_who_reviews`.
- **R12.14 — A worker-level run never stamps.** GIVEN a complete run of a worker-level engine, or a run record without a
  reviewer's level · WHEN `stamp` runs · THEN it refuses, naming the engine and its level. Test:
  `unit tests/review/test_stamp.py::test_worker_level_run_cannot_stamp`.
- **R12.15 — The kind is visible.** GIVEN a verified unit · WHEN `status` runs · THEN its line shows the independence of the
  review, and `status --json` carries the same value. Test: `unit tests/status/test_status.py::test_status_shows_independence`.
- **R12.17 — Model and effort of a run.** GIVEN an engine with `model` and `effort` · WHEN `review` runs · THEN the adapter
  gets both, the run record carries both, and an engine without `model` is refused before any model call. Test:
  `unit tests/review/test_driver.py::test_model_and_effort_are_passed_and_recorded`.
- **R12.19 — Effort by the kind of review.** GIVEN an engine with `effort = "high"` and `effort_by_mode = { change = "medium" }`
  · WHEN a `full` and a `change` review run · THEN the adapter gets `high` and `medium`, and each run records the effort it
  used; a mode that is not named takes `effort`. Test:
  `unit tests/review/test_driver.py::test_effort_depends_on_the_mode`.
- **R12.20 — No limit on serious findings.** GIVEN the review method · WHEN a prompt is built · THEN it asks for every blocking and major
  finding and limits only the minor ones. Test: `unit tests/review/test_driver.py::test_only_minor_findings_are_limited`.
- **R12.21 — A refusal has its finding.** GIVEN an answer with `inventory_complete` or `coverage_confirmed` false, or a row `partial` or
  `contradicts`, and no major or blocking finding · WHEN it is read · THEN the reviewer is asked once more, and told which answer lacks its finding;
  when that answer does not fit or the engine fails, the first one stands.
  Test: `unit tests/review/test_driver.py::test_refusal_without_a_finding_is_asked_again`.
- **R12.18 — Size and spend.** GIVEN a review · WHEN it runs · THEN before the first model call it prints the engine, the
  model, the effort and the size of the review copy, and at the end the input, cached and output tokens, marked as
  estimated when the adapter reported none. Test: `unit tests/review/test_driver.py::test_size_and_spend_are_printed`.
- **R12.16 — Mixed review.** GIVEN a `same-family-clean` run and a worker-level cross-family run on one digest · WHEN `stamp`
  is given both · THEN the stamp is `mixed`; different digests, or an unsettled `contradicts` of the worker-level run,
  are refused. Test: `unit tests/review/test_stamp.py::test_mixed_needs_two_runs_on_one_digest`.
- **R12.12 — The reason of a failure.** GIVEN an engine that reports its error as an event on standard output and an
  unrelated warning on standard error · WHEN the adapter fails · THEN the event's message is shown first. Test:
  `unit tests/review/test_codex_adapter.py::test_error_event_comes_before_stderr`.

## Checks

### R13 — Mechanical checks are stdlib and scoped by the contract · ADDED (azvedi §3, §4) · A17.6

`check` SHALL verify relative links and anchors under the contract's `[render].slug` rule (default `github`), term
format, rule anchors, source keys, label coverage, exactly one status line per article outside code fences located
through `marker.status`, the absence of aliases of different ids that collide after NFC and case folding, the rubric
parts of design §5 located through their marker ids — a missing required part and a present part without its marker
fail, and the goal practice part (`marker.practice`) is optional — and, for every claim planned at E5, an `execution` id
naming a declared `[[execution]]` record, on the contract's scopes, using the standard library only, and SHALL run
without any extra installed.

- **R13.1 — Broken anchor.** GIVEN a link to a missing heading anchor · WHEN `check` runs · THEN it fails with file,
  line and target. Test: `unit tests/checks/test_links.py::test_missing_anchor`.
- **R13.2 — Core imports stdlib only.** GIVEN the core packages · WHEN every module is imported in a fresh interpreter ·
  THEN no module outside the standard library is loaded. Test:
  `unit tests/consumer/test_core_only.py::test_core_imports_stdlib_only`.
- **R13.3 — Slug rules.** GIVEN headings with non-ASCII text and the default `[render].slug` · WHEN anchors are
  computed · THEN they match the GitHub slug rule, not case folding. Test:
  `unit tests/checks/test_links.py::test_unicode_slugs`.
- **R13.4 — Core commands without extras.** GIVEN an environment with only the core installed · WHEN `check` and
  `status` run on a synthetic consumer · THEN they succeed. Test:
  `conf tests/consumer/test_core_only.py::test_core_commands_without_extras`.
- **R13.5 — Malformed term.** GIVEN a term entry outside the contract's term format · WHEN `check` runs · THEN it fails
  with file, line and term. Test: `unit tests/checks/test_terms.py::test_malformed_term`.
- **R13.6 — Broken rule anchor.** GIVEN a reference to a rule anchor that does not exist · WHEN `check` runs · THEN it
  fails with file, line and anchor. Test: `unit tests/checks/test_rule_anchors.py::test_broken_rule_anchor`.
- **R13.7 — One status line.** GIVEN an article with no status line, another with two, and a third with one plus a
  status-like line inside a code fence · WHEN `check` runs · THEN the first two fail naming the file and the count, and
  the third passes. Test: `unit tests/checks/test_articles.py::test_article_defect_fails`.
- **R13.8 — Alias collision.** GIVEN aliases of two different marker ids equal after NFC and case folding · WHEN `check`
  runs · THEN it fails naming both ids and the alias. Test:
  `unit tests/contract/test_markers.py::test_alias_collision_fails`.
- **R13.9 — Missing rubric part.** GIVEN an article with no self-check part · WHEN `check` runs · THEN it fails naming
  the file and `marker.self-check`. Test: `unit tests/checks/test_articles.py::test_article_defect_fails`.
- **R13.10 — Empty part.** GIVEN an article whose marker for a required rubric part is followed directly by the next
  marker · WHEN `check` runs · THEN it fails naming the file and the marker id. Test:
  `unit tests/checks/test_articles.py::test_article_defect_fails`.
- **R13.11 — Goal practice optional.** GIVEN an article with every required part and no `marker.practice` part · WHEN
  `check` runs · THEN it passes. Test: `unit tests/checks/test_articles.py::test_complete_unit_passes_without_practice_part`.
- **R13.13 — New unit without a skeleton.** GIVEN `[check].legacy_units` naming a list and a unit outside it with no
  plan · WHEN `check` runs · THEN it fails naming the unit and the list. Test:
  `unit tests/checks/test_articles.py::test_new_unit_outside_the_legacy_list_needs_a_plan`.
- **R13.14 — Prerequisite not linked.** GIVEN a plan declaring an existing unit the article does not link · WHEN
  `check` runs · THEN it fails naming the prerequisite; a declared unit that does not exist is a note. Test:
  `unit tests/checks/test_articles.py::test_declared_prerequisite_must_be_linked`.
- **R13.15 — Numbers of a run.** GIVEN a unit whose `[[execution]]` states expected numbers · WHEN `check --run` runs on
  it · THEN it runs each command from the project root and fails, naming the unit, the execution and the label, when the
  command ends with a non-zero status, a label is not printed, or a number is outside its tolerance; without `--run` no
  command is started, and `--run` without a path is refused before anything is started. Test:
  `unit tests/checks/test_executions.py::test_run_compares_printed_numbers`.
- **R13.16 — Fewer numbers than computed claims.** GIVEN an execution named by more claims planned at E5 than its
  `expect` has rows · WHEN `check` runs · THEN a note names the execution and both counts. Test:
  `unit tests/checks/test_articles.py::test_fewer_expected_numbers_than_e5_claims_is_a_note`.
- **R13.17 — What was checked.** GIVEN any selection · WHEN `check` ends · THEN after the findings it prints how many
  planned claims, local links and `lib:` keys it looked at, and how many executions it ran out of those declared. Test:
  `unit tests/checks/test_run.py::test_summary_counts_what_was_checked`.
- **R13.18 — Allowed values in the skeleton.** GIVEN a unit made by `new` · WHEN its `README.toml` is read · THEN it lists
  the allowed values of `kind`, `planned_evidence` and `section`, taken from the skeleton schema. Test:
  `unit tests/test_scaffold.py::test_brief_lists_the_allowed_values`.

## Graph and plans

### R14 — The minimal graph is an in-memory projection · ADDED (D-GRAPH-STATE (a), D-GRAPH-V1 (a), D-PROPOSALS, D-TRACKS) · A17.8

`graph` SHALL build `unit`, `gap` and `requires` (hard/soft, optionally conditional) from declarations in memory, SHALL
write no tracked file, SHALL record `asserted_by` and `extracted_by` per edge, and SHALL report hard cycles as errors
for the affected plans; an unacknowledged `model-proposed` edge SHALL never enter closure, ordering or cycle
detection and SHALL be listed in the plan's `proposals` section with the order change it would cause; a
human-declared edge from an unstamped unit SHALL be flagged `unreviewed-ordering`. Three declaration states SHALL stay
distinct: an explicit empty declaration (the prerequisites marker with the contract's `label.none`: the unit needs
nothing), no declaration (`unknown`, reported as uncertainty) and a declared prerequisite that resolves to no unit
(`gap`). Conditional edges whose goal, role or branch condition does not hold for the selected track SHALL be dropped
before the closure is built and before cycles are detected. `azvedi graph` SHALL print a byte-stable dump: nodes and
edges sorted by id, one canonical line each, fields in a fixed order.

- **R14.1 — Unknown vs gap.** GIVEN one unit without a prerequisite declaration and one declaring a missing unit · WHEN
  built · THEN the first is `unknown` and the second yields a `gap` node. Test:
  `unit tests/graph/test_build.py::test_unknown_distinct_from_gap`.
- **R14.2 — Hard cycle.** GIVEN A requires B requires A (hard) · WHEN a plan touching A is built · THEN it fails naming
  the cycle; a plan not touching it succeeds. Test: `unit tests/graph/test_build.py::test_hard_cycle_scoped_error`.
- **R14.3 — Nothing written.** GIVEN a synthetic consumer with a clean working tree · WHEN `check` and `plan` run · THEN
  `git status` is unchanged. Test: `conf tests/consumer/test_synthetic_consumer.py::test_no_tracked_writes`.
- **R14.4 — Unreviewed ordering.** GIVEN a hard `requires` edge declared by a human in a draft unit · WHEN a study plan
  uses it · THEN the step is flagged `unreviewed-ordering`. Test:
  `unit tests/plan/test_study.py::test_unreviewed_ordering_flagged`.
- **R14.5 — Proposals do not order.** GIVEN an unacknowledged `model-proposed` edge B requires A · WHEN `plan study`
  runs · THEN the order ignores it and the `proposals` section lists the edge with the order change it would cause.
  Test: `unit tests/plan/test_study.py::test_proposals_listed_not_ordered`.
- **R14.6 — Proposed cycle is no error.** GIVEN a human hard edge A requires B and an unacknowledged `model-proposed`
  edge B requires A · WHEN a plan touching A is built · THEN it succeeds and lists the proposal. Test:
  `unit tests/graph/test_build.py::test_proposed_edge_outside_cycle_detection`.
- **R14.7 — Acknowledged edge orders.** GIVEN the same proposal acknowledged by a human · WHEN a plan touching A is
  built · THEN it fails naming the cycle. Test:
  `unit tests/graph/test_build.py::test_acknowledged_edge_in_cycle_detection`.
- **R14.8 — Three declaration states.** GIVEN one unit whose prerequisites marker carries `label.none`, one without a
  prerequisite declaration and one declaring a missing unit · WHEN the graph is built and a plan reads all three · THEN
  the first has no prerequisites and no uncertainty, the second is reported as `unknown` uncertainty, and the third
  yields a `gap` node. Test: `unit tests/graph/test_build.py::test_three_declaration_states`.
- **R14.9 — Cycle in another branch.** GIVEN a hard cycle formed only by edges conditional on branch `b` · WHEN a plan
  is built for a track on branch `a`, then for a track on branch `b` · THEN the first succeeds with those edges dropped
  before closure and cycle detection, and the second fails naming the cycle. Test:
  `unit tests/graph/test_build.py::test_cycle_in_other_branch_filtered`.
- **R14.10 — Byte-stable dump.** GIVEN the same declarations read twice, the second time with the input files listed
  in reverse order · WHEN `azvedi graph` dumps both · THEN the dumps are byte-identical, and changing one edge changes
  exactly that edge's line. Test: `unit tests/graph/test_dump.py::test_dump_byte_stable`.

- **R14.11 — Links of the text.** GIVEN a unit without `[plan]` whose prerequisites part links a unit, a section page and an outside address · WHEN built · THEN the
  first is a `text` edge, the second is reported as a link to a section and draws no edge, the third is nothing; with `[plan]` the part is not read. Test:
  `unit tests/graph/test_declarations.py::test_text_links`.
- **R14.12 — A circle of text links.** GIVEN A links B, B links A, and C requires A · WHEN a plan for C is built · THEN it succeeds, holds A and B before C and
  names the circle; when both edges are `required` it is R14.2. Test: `unit tests/graph/test_build.py::test_text_circle_named_not_refused`.
- **R14.13 — Helpful and conditional entries.** GIVEN `[[plan.prerequisite]]` entries with `need = "helpful"` and with `when` · WHEN planned · THEN a helpful unit is
  added by nothing and only breaks ties, and an entry holds only when every named condition equals the track's. Test:
  `unit tests/graph/test_declarations.py::test_entries`.
- **R14.14 — Named twice.** GIVEN a unit named in the list and in an entry, or in two entries with the same `when` · WHEN `check` or a plan runs · THEN it is an
  error naming the unit and the file. Test: `unit tests/graph/test_declarations.py::test_named_twice`.
- **R14.15 — A plan being filled in.** GIVEN a `[plan]` whose outcome, example or self-check is still empty, as `azvedi new` writes it · WHEN the graph or a plan is
  built · THEN stderr names the file and the exit code does not change; until it names prerequisites the links of the article count, and without any the unit is `unknown`. `check` still
  refuses it. Test: `unit tests/graph/test_dump.py::test_a_plan_being_filled_in_stops_nothing`.

### R15 — Study and author plans are deterministic · ADDED (D-TRACKS, azvedi §11) · A17.8

`plan study` SHALL be computed for one track: the track `--track` names from `[plan.tracks.<id>]`, an ad-hoc track
with the default goal for `--outcome`, else the contract's default track; an undeclared track SHALL fail naming it; a
track's route SHALL only break ties, and the route step SHALL be skipped when the track has no route. It SHALL output
the prerequisite closure of the track's targets in topological order with the tie-break chain hard order → soft edges
→ route preference → status preference → unit id, including drafts unless `--verified-only`; `plan author` SHALL list
missing or unverified units blocking the track's targets ranked by outcomes unblocked. Every plan SHALL list for each
step the targets that require it, SHALL report each target it cannot reach with its blocking dependency path (a
`gap`, a hard cycle, or a prerequisite excluded by `--verified-only`) and what resolving each blocker would make
available, and SHALL still schedule the unaffected targets.

- **R15.1 — Reproducible.** GIVEN the same inputs and planning date · WHEN the plan is built twice · THEN outputs are
  byte-identical. Test: `unit tests/plan/test_study.py::test_plan_reproducible`.
- **R15.2 — Conditional edge.** GIVEN an edge conditional on role `developer` · WHEN planning for another role · THEN
  the edge is inactive. Test: `unit tests/plan/test_study.py::test_conditional_edge_inactive`.
- **R15.3 — Replaces silent cycle drop.** GIVEN the reference route fixture with conflicting route preferences · WHEN
  planned · THEN conflicts are reported, not silently dropped. Test:
  `conf tests/parity/test_reference_baseline.py::test_route_conflicts_reported`.
- **R15.4 — Author plan.** GIVEN two gaps blocking one and three outcomes · WHEN `plan author` runs · THEN the gap
  blocking three is first. Test: `unit tests/plan/test_author.py::test_rank_by_unblocked_outcomes`.
- **R15.5 — Default track.** GIVEN no `--track` or `--outcome` and a contract naming a default track · WHEN `plan study`
  runs · THEN the plan is computed for that track's targets and conditions. Test:
  `unit tests/plan/test_study.py::test_default_track_selected`.
- **R15.6 — No route.** GIVEN a track without a route and two units tied after soft edges · WHEN `plan study` runs ·
  THEN the route step is skipped and the tie falls to status preference, then unit id. Test:
  `unit tests/plan/test_study.py::test_no_route_skips_route_step`.
- **R15.7 — Undeclared track.** GIVEN `--track` naming a track absent from `[plan.tracks]` · WHEN `plan study` runs ·
  THEN it fails naming the track. Test: `unit tests/plan/test_study.py::test_undeclared_track_fails`.
- **R15.8 — Shared foundation.** GIVEN two targets that both require one foundation unit · WHEN `plan study` runs for a
  track selecting both · THEN the foundation is one step and that step lists both targets. Test:
  `unit tests/plan/test_explain.py::test_shared_step_lists_targets`.
- **R15.9 — Role-specific blocker.** GIVEN the same two targets and a track for a role whose conditional edge makes one
  target also require an unwritten unit · WHEN `plan study` runs · THEN the foundation and the unaffected target are
  scheduled, and the other target is reported with its blocking path to the `gap` and with writing that unit making it
  available. Test: `unit tests/plan/test_explain.py::test_blocked_target_path_reported`.
- **R15.10 — Proposed cycle leaves the plan unchanged.** GIVEN the track of R15.8 and an unacknowledged
  `model-proposed` edge that would close a cycle through the foundation · WHEN the plan is built with and without that
  proposal · THEN the steps and blocker reports are byte-identical, and only the `proposals` section lists the edge.
  Test: `unit tests/plan/test_explain.py::test_proposed_cycle_plan_identical`.
- **R15.11 — Draft foundation under verified-only.** GIVEN the track of R15.8 with the foundation a draft · WHEN
  `plan study --verified-only` runs · THEN both targets are reported unreachable with the foundation, excluded by
  `--verified-only`, as their blocker, and verifying it is reported as making both available. Test:
  `unit tests/plan/test_explain.py::test_verified_only_blocker_reported`.

- **R15.12 — A folder as target.** GIVEN a target that is a folder, one that is a unit and one that holds no unit · WHEN planned · THEN the units under the folder
  and the unit are targets and the third is reported as a gap. Test: `unit tests/plan/test_study.py::test_folder_target`.
- **R15.13 — Every unit.** GIVEN no track in the contract, or a track without targets · WHEN planned · THEN every unit is a target. Test:
  `unit tests/plan/test_study.py::test_no_track_covers_every_unit`.
- **R15.14 — The route is not held back.** GIVEN a route naming R1 then R2, and R1 requires P that the route does not name · WHEN planned · THEN the order is P,
  R1, R2. Test: `unit tests/plan/test_study.py::test_route_place_is_inherited`.
- **R15.15 — Exit codes.** GIVEN a target that needs a circle of `required` edges and another stopped only by a gap · WHEN `plan study` runs · THEN it exits 1
  for the circle and 0 for the gap alone; a broken data file or article exits 2 with its path and no traceback. Test:
  `unit tests/graph/test_build.py::test_hard_cycle_scoped_error`, `unit tests/plan/test_explain.py::test_blocked_target_path_reported`,
  `unit tests/graph/test_dump.py::test_broken_files_are_refused`.
- **R15.16 — The material language.** GIVEN a language with a catalogue of plan strings and one without · WHEN a plan is printed · THEN the first is in that
  language and the second in English. Test: `unit tests/plan/test_study.py::test_words_of_the_material_language`.
- **R15.17 — Long lists.** GIVEN more than 20 unreachable targets · WHEN printed as text · THEN 20 are listed with a count of the rest, and `--json` holds all.
  Test: `unit tests/plan/test_explain.py::test_long_lists_are_cut_in_text_only`.
- **R15.18 — A proposal's effect.** GIVEN a proposal that would reorder steps and one that would block a target · WHEN planned · THEN each names what it adds,
  drops and moves. Test: `unit tests/plan/test_study.py::test_a_proposal_reports_what_moves_and_what_it_blocks`.
- **R15.19 — A circle stands whole.** GIVEN a circle of text links, a unit outside that one of its units needs and a target that needs another of them · WHEN
  planned · THEN the outside unit comes first, then the units of the circle one after another, then the target. Test:
  `unit tests/graph/test_build.py::test_a_circle_stands_whole_before_what_needs_it`.

Built: R14–R17 (`azvedi graph`, `azvedi plan study|revision|author|by-date`). Not built: outcome priorities other than the order a track declares its targets
in, outline items as targets, minutes for practice. No data file records an editorial restamp yet (A17.18), so `plan revision`
counts an attempt only at the unit's current digest; R17.5 holds in the readiness function.

### R16 — Revision follows the ladder and learner outcomes · ADDED (azvedi §11) · A17.8

`plan revision` SHALL compute due units from the contract's ladder and the learner state, and the learner state SHALL
record attempts `{task, result, at, digest}` with result `completed | needs-repeat | not-attempted`.

- **R16.1 — Ladder step.** GIVEN box 2 and a `completed` attempt · WHEN the step function gets it · THEN box 3 and due = today +
  ladder[2]. Test: `unit tests/plan/test_revision.py::test_ladder_step`.
- **R16.2 — Needs repeat.** GIVEN box 4 and `needs-repeat` · WHEN the step function gets it · THEN box 0, due today. Test:
  `unit tests/plan/test_revision.py::test_needs_repeat_resets`.
- **R16.3 — Reference state.** GIVEN a reference `state.json` v2 fixture · WHEN read · THEN every entry is preserved.
  Test: `unit tests/plan/test_learner_state.py::test_reference_state_v2_read`.
- **R16.4 — Completed before the date.** GIVEN a `ready` unit not yet due · WHEN it is completed again · THEN its box and date stay; a unit without a date, in
  `review` or due today moves up. Test: `unit tests/plan/test_revision.py::test_completed_before_the_date_keeps_box_and_date`.
- **R16.5 — Not attempted.** GIVEN `not-attempted` · WHEN the step function gets it · THEN nothing changes. Test:
  `unit tests/plan/test_revision.py::test_not_attempted_changes_nothing`.
- **R16.6 — Never read as empty.** GIVEN a state file that is missing, is not JSON, has another version or holds a malformed entry · WHEN read · THEN the error
  names the file, and for an entry the unit and the value. Test: `unit tests/plan/test_learner_state.py::test_unreadable_file_is_never_empty`,
  `unit tests/plan/test_learner_state.py::test_malformed_entry_is_named`.
- **R16.7 — Which file.** GIVEN no `[plan].learner_state` and no `--state` · WHEN `plan revision` runs · THEN it exits 2 and says how to set the key; `--state`
  names another copy for one call. Test: `unit tests/plan/test_revision.py::test_state_option_and_missing_key`.
- **R16.8 — Ladder of the contract.** GIVEN `[plan].ladder` · WHEN read · THEN it is positive whole days, strictly increasing, else a contract error; without it
  `[3, 7, 14, 30, 60, 120]`. Test: `unit tests/contract/test_contract.py::test_ladder_and_learner_state`.
- **R16.9 — What is due.** GIVEN units due, due later, studied without a date and not studied · WHEN `plan revision` runs for a date · THEN the due ones are
  listed, the earliest date first, then the lower box, then the id, and the others are counted. Test: `unit tests/plan/test_revision.py::test_due_units_in_order`.
- **R16.10 — Scope.** GIVEN `--track`, `--outcome` or neither · WHEN planned · THEN only the targets and all they need are listed, without a track every unit, and
  a target with no unit is named. Test: `unit tests/plan/test_revision.py::test_track_limits_to_targets_and_what_they_need`.
- **R16.11 — Nothing due.** GIVEN no due unit · WHEN printed as text · THEN exit 0 and one line with the nearest date. Test:
  `unit tests/plan/test_revision.py::test_nothing_due_is_one_line`.
- **R16.12 — Moved and unknown ids.** GIVEN entries under a moved id and an id with no unit · WHEN planned · THEN the first goes through `[aliases]` and the second
  is noted; two entries for one unit are an error. Test: `unit tests/plan/test_revision.py::test_moved_and_unknown_ids`.
- **R16.13 — Status and readiness apart.** GIVEN two draft units with a completed attempt at one unit's current digest · WHEN planned · THEN each line keeps its
  material status and only that unit is `demonstrated`; `changed-after-review` is shown and changes nothing else. Test:
  `unit tests/plan/test_revision.py::test_demonstrated_is_apart_from_status`, `unit tests/plan/test_revision.py::test_changed_after_review_is_only_shown`.
- **R16.14 — Long lists and language.** GIVEN more than 20 due units in a Russian course · WHEN printed · THEN the text is Russian, lists 20 and counts the rest,
  and `--json` holds all. Test: `unit tests/plan/test_revision.py::test_long_lists_and_words`.
- **R16.15 — Read only.** GIVEN a project with a state file · WHEN `plan revision` runs · THEN no file changes. Test:
  `unit tests/plan/test_revision.py::test_nothing_written`.
- **R16.16 — Studied in the study plan.** GIVEN a state file · WHEN `plan study` runs · THEN a step whose unit is `ready` is flagged `studied`, order and membership
  stay; without the key or `--state` the output has nothing of it. Test: `unit tests/plan/test_revision.py::test_study_flags_studied_units_only_with_a_state`.

### R17 — By-date plans fit one budget or explain the shortfall · ADDED (D-TRACKS, azvedi §11) · A17.9

`plan by-date` SHALL allocate weekly hours across first study, due revision and goal practice, counting a prerequisite
shared by several targets once, its practice line counting the track's units that carry a goal practice part
(`marker.practice`); SHALL take a unit's effort from its skeleton's `effort_minutes`, else from the contract's
`[plan.effort].study`, else report it unknown, never guessed; SHALL show in its feasibility report the longest chain of
hard prerequisites in weeks (its summed declared effort at the weekly budget, unknown effort reported as such) against
the weeks remaining and mark a target whose chain exceeds them infeasible whatever the rest of the budget, and when
the selection does not fit SHALL return a prerequisite-closed partial plan by declared priority with uncovered
outcomes and reasons, and SHALL give the time those covered leave to the units of the uncovered ones that hours or a
chain left out, never at the cost of a covered unit or a revision; readiness SHALL count an outcome as demonstrated only from a completed attempt of the unit's
self-check or of a task in its goal practice part whose digest is the unit's current digest or reaches it only
through editorial restamps, and an attempt without a digest SHALL stay history only.

- **R17.1 — Fits.** GIVEN effort within the budget · WHEN planned · THEN every selected outcome is scheduled before the
  deadline. Test: `unit tests/plan/test_by_date.py::test_fits_budget`.
- **R17.2 — Does not fit.** GIVEN effort exceeding the budget · WHEN planned · THEN lower-priority outcomes are listed
  as uncovered with reason `insufficient-hours`, and every scheduled outcome's prerequisites are scheduled. Test:
  `unit tests/plan/test_by_date.py::test_partial_plan_prerequisite_closed`.
- **R17.3 — Unknown effort.** GIVEN units without effort estimates · WHEN planned · THEN they are reported as
  uncertainty, not assigned a guessed value. Test: `unit tests/plan/test_by_date.py::test_unknown_effort_reported`.
- **R17.4 — Demonstrated.** GIVEN a completed self-check attempt whose digest precedes a substantive change of the unit
  · WHEN readiness is computed · THEN the outcome is not demonstrated. Test:
  `unit tests/plan/test_learner_state.py::test_demonstrated_after_current_digest`.
- **R17.5 — Editorial restamps.** GIVEN a completed attempt at digest X and a unit that reached its current digest from
  X only through editorial restamps · WHEN readiness is computed · THEN the outcome is demonstrated. Test:
  `unit tests/plan/test_learner_state.py::test_demonstrated_through_editorial_restamps`.
- **R17.6 — Legacy attempt.** GIVEN a completed attempt without a digest · WHEN readiness is computed · THEN the attempt
  is kept as history and the outcome is not demonstrated. Test:
  `unit tests/plan/test_learner_state.py::test_attempt_without_digest_not_counted`.
- **R17.7 — Shared prerequisite budgeted once.** GIVEN two targets sharing one foundation and a budget that fits the
  foundation's effort once but not twice alongside both targets · WHEN planned · THEN both targets are scheduled and
  the foundation's effort is counted once. Test:
  `unit tests/plan/test_by_date.py::test_shared_prerequisite_budgeted_once`.
- **R17.8 — Longest hard chain.** GIVEN a track whose longest chain of hard prerequisites runs through four units and a
  deadline five weeks away · WHEN planned · THEN the feasibility report names that chain's units in order next to the
  five weeks remaining. Test: `unit tests/plan/test_by_date.py::test_feasibility_reports_longest_chain`.
- **R17.9 — Chain longer than the deadline.** GIVEN a target whose hard chain needs six weeks of declared effort at the
  weekly budget, a deadline four weeks away and spare hours in the total budget · WHEN planned · THEN that target is
  reported infeasible naming the chain, and the other targets are still scheduled. Test:
  `unit tests/plan/test_by_date.py::test_chain_exceeds_deadline_infeasible`.
- **R17.10 — Effort sources.** GIVEN one unit whose skeleton declares `effort_minutes = 40` and one without it · WHEN
  planned with `[plan.effort].study = 30`, then without it · THEN their efforts are 40 and 30, then 40 and unknown, the
  last reported as uncertainty. Test:
  `unit tests/plan/test_by_date.py::test_effort_skeleton_then_kind_default`.
- **R17.11 — Practice task demonstrates.** GIVEN a completed attempt, at the unit's current digest, of a task in its
  goal practice part · WHEN readiness is computed · THEN the outcome is demonstrated. Test:
  `unit tests/plan/test_learner_state.py::test_practice_attempt_demonstrates`.
- **R17.12 — Practice line.** GIVEN a track of three units, two of them with a goal practice part · WHEN `plan by-date`
  runs · THEN its practice line counts two units. Test:
  `unit tests/plan/test_by_date.py::test_practice_line_counts_practice_units`.
- **R17.13 — Revisions before new units.** GIVEN units of the learner state due within a week · WHEN planned · THEN their `[plan.effort].revision` minutes are
  taken first, a unit in the state is never studied again, and new units get the rest. Test: `unit tests/plan/test_by_date.py::test_revisions_take_time_before_new_units`.
- **R17.14 — Revisions of this plan.** GIVEN a unit finished in a week · WHEN planned · THEN it enters the ladder at that week's end and each revision, assumed
  done on its date and completed, sets the next one; the output says so. Test: `unit tests/plan/test_by_date.py::test_revisions_of_units_learned_in_this_plan`.
- **R17.15 — Overdue and carried.** GIVEN overdue revisions of more minutes than a week has · WHEN planned · THEN they start in the first week and the rest goes to
  the next one before anything new. Test: `unit tests/plan/test_by_date.py::test_overdue_revisions_come_first_and_carry_over`.
- **R17.16 — Unpaid at the deadline.** GIVEN a revision due before the deadline that the weeks cannot pay · WHEN planned · THEN it is counted and the plan does not
  fit. Test: `unit tests/plan/test_by_date.py::test_revisions_that_do_not_fit_are_counted`.
- **R17.17 — Weeks.** GIVEN a unit longer than a week's time and a deadline that leaves three days over · WHEN planned · THEN the unit goes on as `continued`, weeks
  run from the planning date, the deadline is no study day and the last week has its share of the minutes by days. Test:
  `unit tests/plan/test_by_date.py::test_a_unit_over_two_weeks_and_a_short_last_week`.
- **R17.18 — Missing material.** GIVEN a target that needs a gap or a circle of `required` edges · WHEN planned · THEN it is uncovered as `missing-material` with the
  path, the others are planned, and only the circle makes exit 1. Test: `unit tests/plan/test_by_date.py::test_missing_material_and_circle`.
- **R17.19 — Weekly hours.** GIVEN `[plan].hours_per_week` · WHEN `--hours` is given · THEN it replaces the key. Test:
  `unit tests/plan/test_by_date.py::test_hours_of_the_call_replace_the_contract`.
- **R17.20 — Wrong input.** GIVEN no weekly hours, hours or times not above 0, or `--by` not after the planning date · WHEN run · THEN exit 2 names what to fix.
  Test: `unit tests/plan/test_by_date.py::test_input_errors`, `unit tests/plan/test_by_date.py::test_wrong_times_in_the_contract`.
- **R17.21 — Language and no state.** GIVEN no learner state, in an English and a Russian course · WHEN printed · THEN one line says nothing counts as studied, and
  weeks with nothing in them share one line. Test: `unit tests/plan/test_by_date.py::test_both_languages_and_no_state`.
- **R17.22 — Long lists.** GIVEN more than 20 uncovered targets · WHEN printed as text · THEN 20 are listed with a count of the rest, and `--json` holds all. Test:
  `unit tests/plan/test_by_date.py::test_long_lists_are_cut_in_text_only`.
- **R17.23 — Read only.** GIVEN a project with a state file · WHEN `plan by-date` runs · THEN no file changes. Test: `unit tests/plan/test_by_date.py::test_nothing_written`.
- **R17.24 — Time left.** GIVEN uncovered targets of reason `insufficient-hours` or `chain-too-long` and time the covered ones leave · WHEN planned · THEN their
  unstudied units are laid out after all covered units, target by target in the track's order and each in the study order, a prerequisite before what needs it;
  such a target stays uncovered, nothing is added when every target is covered, and a unit needed only for missing material is never begun. Test:
  `unit tests/plan/test_by_date.py::test_time_left_is_filled`, `unit tests/plan/test_by_date.py::test_only_missing_material_has_its_own_heading`.
- **R17.25 — What an added unit may cost.** GIVEN time left · WHEN a unit is tried · THEN it is taken only when its prerequisites are studied or taken, it is begun
  before the deadline and every revision due before the deadline is still paid; the study of covered units keeps its weeks. The first added unit that is not
  finished by the deadline runs over it and is the last one added; a unit refused is not tried again, nor is one that needs it. Test:
  `unit tests/plan/test_by_date.py::test_filling_keeps_the_weeks_of_covered_targets`, `unit tests/plan/test_by_date.py::test_added_unit_never_leaves_a_revision_unpaid`.
- **R17.26 — Added units are marked.** GIVEN an added unit · WHEN printed · THEN its line carries a short mark that one line explains, and `--json` holds in
  `added_for` the first uncovered target that needs it, empty for other units; "hours needed", the practice line and the longest chain do not change. Test:
  `unit tests/plan/test_by_date.py::test_time_left_is_filled`.
- **R17.27 — Only material is missing.** GIVEN every uncovered target is `missing-material` and every revision is paid · WHEN printed as text · THEN the heading says
  that everything written fits and counts the targets without material; `fits` in `--json` stays false. Test:
  `unit tests/plan/test_by_date.py::test_only_missing_material_has_its_own_heading`.

## Similarity and decisions

### R18 — Similarity proposals never carry authority · ADDED (D-DECISION (a), D-PROPOSALS) · A17.11

The similarity port SHALL return ranked proposals for the points `placement`, `duplicate`, `prerequisite` and
`change-class` with a stdlib lexical default, SHALL reach an external decision module only through a configured
process or library adapter using its `ask`/`answer`/`outcome` messages, and no proposal SHALL change a status, a stamp,
a plan order or an evidence row; an adapter's embedding score SHALL only rank candidates and SHALL never be a
tool-level fact; the model and revision an answer names SHALL be recorded with the proposal, and an answer naming none
SHALL be refused; the `capture` skill SHALL place a draft in the holding pen with a `placement` proposal, which orders
and stamps nothing.

- **R18.1 — Lexical default.** GIVEN no adapter configured · WHEN `placement` is asked for a draft · THEN ranked units
  are returned using only the standard library. Test: `unit tests/similarity/test_port.py::test_lexical_default`.
- **R18.2 — Process adapter.** GIVEN a fake process adapter · WHEN a point is asked · THEN a valid `ask` message is sent
  and the `answer` is parsed. Test: `unit tests/similarity/test_adapter.py::test_process_adapter_roundtrip`.
- **R18.3 — Proposal only.** GIVEN a `prerequisite` proposal · WHEN a plan is built before human acknowledgement · THEN
  the edge is absent from the ordering and listed in the plan's `proposals` section. Test:
  `unit tests/similarity/test_port.py::test_proposal_not_authoritative`.
- **R18.4 — Outcome fed back.** GIVEN an accepted proposal · WHEN the human accepts it · THEN an `outcome` message with
  source `owner` is emitted to the adapter. Test: `unit tests/similarity/test_adapter.py::test_outcome_emitted`.
- **R18.5 — Embedding score has no authority.** GIVEN a fake adapter whose embedding scores rank a different candidate
  first for `placement` and `prerequisite` · WHEN `status`, `plan study` and `stamp` run with and without that adapter ·
  THEN the statuses, the plan's steps outside the `proposals` section and the stamp records are byte-identical. Test:
  `unit tests/similarity/test_adapter.py::test_embedding_score_no_authority`.
- **R18.6 — Answer without a model.** GIVEN a fake adapter whose `answer` names no model or revision · WHEN a point is
  asked · THEN the answer is refused naming the adapter, and no proposal is recorded. Test:
  `unit tests/similarity/test_adapter.py::test_answer_without_model_refused`.
- **R18.7 — Capture into the holding pen.** GIVEN a draft idea captured through the `capture` skill · WHEN it is stored
  · THEN the draft sits in the holding pen with a ranked `placement` proposal, and statuses, stamp records and the
  plan's steps are byte-identical to before. Test:
  `unit tests/similarity/test_capture.py::test_capture_proposes_placement_only`.
- **R18.8 — Duplicate leaves the subject out.** GIVEN a unit id in any form other commands accept, or the path of its
  article · WHEN `similar` is asked for `duplicate` · THEN other units are ranked, never that one, and no file of the
  project changes. Test: `unit tests/similarity/test_similar_command.py::test_duplicate_leaves_the_unit_out`.
- **R18.9 — Same input, same output.** GIVEN units of equal score · WHEN they are ranked · THEN they stand by unit id,
  whatever order they were read in, and scores are rounded. Test:
  `unit tests/similarity/test_port.py::test_rank_orders_equal_scores_by_unit_and_leaves_the_subject_out`.
- **R18.10 — The author chooses.** GIVEN a draft that is no unit · WHEN `placement` is asked · THEN sections are ranked,
  each with the units that speak for it, and the tool says that a new unit or a part of one is the author's choice.
  Test: `unit tests/similarity/test_similar_command.py::test_placement_leaves_the_choice_to_the_author`.
- **R18.11 — Declared prerequisites are not proposed.** GIVEN a unit whose `[plan]` declares a prerequisite · WHEN
  `prerequisite` is asked · THEN that unit is not listed. Test:
  `unit tests/similarity/test_similar_command.py::test_prerequisite_leaves_out_the_declared`.
- **R18.12 — Refusal.** GIVEN a subject that does not fit the point, holds no words or cannot be read · WHEN `similar`
  runs · THEN it prints one message and exits 2. Test: `unit tests/similarity/test_similar_command.py::test_refusals`.

Built: R18.1, R18.8–R18.12. Not built: R18.2–R18.7 (adapter, plan, `capture` skill).

## Attachment

### R19 — Attach, sync and verify without touching hand-written text · CHANGED (D-AGENTS-BLOCK, ADR 0005 D12) · A17.10

`init`, `sync` and `update` SHALL keep the block of `AGENTS.md` and the generated wrappers, copy no method text, keep a hashed record in
`.azvedi.toml`, preserve all text outside the managed block, report drift with `sync --check`, and never commit; every
verb SHALL write only the outputs design §14 declares for it — `verify`, `sync --check`, `check` and `graph` nothing,
and `update` never `study.toml`, printing pending contract migrations instead.

- **R19.1 — Managed block only.** GIVEN an `AGENTS.md` with hand-written text · WHEN `sync` runs · THEN only the managed
  block changes. Test: `unit tests/attach/test_sync.py::test_hand_text_preserved`.
- **R19.2 — Drift.** GIVEN a block edited by hand, or `[attach.rules]` changed after the last `sync` · WHEN `sync --check` runs · THEN it fails naming
  `AGENTS.md`. Test: `unit tests/attach/test_sync.py::test_drift_reported`.
- **R19.3 — Clean install.** GIVEN a synthetic consumer and a built wheel · WHEN `init` then `verify` run · THEN verify
  passes. Test: `conf tests/consumer/test_synthetic_consumer.py::test_clean_install`.
- **R19.4 — Generated wrappers marked.** GIVEN two harnesses configured · WHEN `sync` runs · THEN each wrapper carries a
  generated marker and hand-written skills are untouched. Test:
  `conf tests/attach/test_wrappers.py::test_generated_wrappers_marked`.
- **R19.5 — Update leaves the contract.** GIVEN a contract at schema N-1 and a package with a migration to N · WHEN
  `update` runs · THEN `study.toml` is byte-identical and the pending migration is printed. Test:
  `unit tests/attach/test_update.py::test_update_never_writes_contract`.
- **R19.6 — Checks write nothing.** GIVEN a synced consumer, its block edited · WHEN `verify` and
  `sync --check` run · THEN both report the drift and no file changes. Test:
  `unit tests/attach/test_sync.py::test_check_verbs_write_nothing`.
- **R19.7 — Clean checkout.** GIVEN a clean checkout of a synthetic consumer · WHEN
  `azvedi sync && azvedi sync --check` runs · THEN both succeed. Test:
  `conf tests/consumer/test_synthetic_consumer.py::test_clean_checkout_sync_sequence`.
- **R19.8 — Writes per verb.** GIVEN a synthetic consumer · WHEN each verb runs · THEN the changed paths are a subset of
  the outputs design §14 declares for that verb. Test:
  `conf tests/consumer/test_synthetic_consumer.py::test_verb_writes_declared_only`.
- **R19.9 — The project's files in the row.** GIVEN `[attach.rules]` with files for `author` · WHEN `sync` runs · THEN the author's row of the block names the method's pages and those files;
  a file that does not exist is reported by `verify`. Test: `unit tests/attach/test_sync.py::test_block_names_the_files_of_the_project`.
- **R19.10 — First attach.** GIVEN no `AGENTS.md`, or one without the block · WHEN `init` runs · THEN the file is created with the block, or the block is appended and every other byte kept; an existing
  `CLAUDE.md` is left alone, and `verify` reports one that does not lead to `AGENTS.md`. Test: `unit tests/attach/test_sync.py::test_first_attach`.

- **R19.11 — The newest release.** GIVEN release tags and pre-release tags at the repository · WHEN `update` runs without `--ref` · THEN the pin moves
  to the newest final `vX.Y.Z`, compared as numbers, with `uv add` for the one table that declares azvedi, its extras and marker kept. Test:
  `unit tests/attach/test_update.py::test_newest_final_tag_by_number`, `::test_the_table_that_declares_it_is_moved`.
- **R19.12 — Direction.** GIVEN a project at or past the newest release · WHEN `update` runs without `--ref` · THEN the pin stays and only the realign runs;
  with `--ref` an older release is taken and called a rollback. Test: `unit tests/attach/test_update.py::test_never_back_without_ref`, `::test_rollback_with_ref`.
- **R19.13 — A local folder stays.** GIVEN azvedi taken from a folder · WHEN `update` runs without `--ref` · THEN the pin is not moved, the output says how to
  move to a release, and the realign runs. Test: `unit tests/attach/test_update.py::test_folder_is_left_without_ref`.
- **R19.14 — Refusals change nothing.** GIVEN no release, no `git`, no network or more than 60 s, a `--ref` or `--repo` beginning with `-`, no `study.toml`,
  no `uv`, another manager, or azvedi declared not exactly once · WHEN `update` runs · THEN it exits 2 naming the reason and no file changes; when the pin
  cannot be moved by the tool, it prints the line to pin and the commands to run. Test:
  `unit tests/attach/test_update.py::test_no_target_or_no_tool_changes_nothing`, `::test_slow_network_is_an_error`, `::test_refusal_leaves_every_file`,
  `::test_without_a_contract_nothing_runs`.
- **R19.15 — A failed move is undone.** GIVEN `uv add` fails · THEN `pyproject.toml` and `uv.lock` are as before, byte for byte, the exit is 2 and the end of
  uv's output is shown. Test: `unit tests/attach/test_update.py::test_failed_uv_add_restores_both_files`.
- **R19.16 — Realign by the new program.** GIVEN the pin moved or stayed · THEN the project's own azvedi runs `init`, `sync --check`, `verify`, the first
  failure ends the run with its exit code, and nothing is staged or committed. Test:
  `unit tests/attach/test_update.py::test_realign_stops_at_the_first_failure`.
- **R19.17 — Both starting forms with the real uv.** GIVEN azvedi taken from a folder, or pinned `azvedi @ git+URL@vX` · WHEN `update` runs against a local
  repository · THEN one declaration remains and points at the release. Test: `conf tests/attach/test_update.py::test_real_uv_moves_the_pin`.
- **R19.18 — One version.** WHEN `azvedi --version` runs · THEN it prints `azvedi.__version__`, which the build reads too. Test:
  `unit tests/attach/test_update.py::test_version`.

Built. No contract migration exists yet: where R19.5 and the statement above say that the pending migration is printed, `update` prints the schema of
`study.toml` and the schema the release reads, exits 1 and leaves the change to the owner; `migrate` is not built.

## Measurements and the reference

### R20 — Measurements are harness-neutral records · ADDED (azvedi §13) · A17.12

`metrics` SHALL write cost, review-yield, evidence-coverage and learner records in one harness-neutral format, with
harness log readers as adapters.

- **R20.1 — Two adapters, one format.** GIVEN logs from two harness fixtures · WHEN collected · THEN both produce
  records of the same schema. Test: `unit tests/metrics/test_cost.py::test_adapters_share_schema`.
- **R20.2 — Pilot measures.** GIVEN the M0 pilot · WHEN it completes · THEN tokens by work level and kind, cost per
  accepted unit, time to acceptance, missed key defects and rework scope are recorded per attempt. Test: `live M1`.
- **R20.3 — Spend by level.** GIVEN driver runs at the `worker`, `author` and `verifier` levels, one escalation and one
  tool-rejected card · WHEN `metrics` collects · THEN records carry level, kind, input, cached input and output tokens,
  the escalation trigger and the rejection count. Test: `unit tests/metrics/test_cost.py::test_spend_by_level_and_kind`.
- **R20.4 — One answer counted once.** GIVEN a session log that writes one answer on several lines with growing counts, a
  copy of the session and a subagent log · WHEN `metrics cost` reads them · THEN each message id counts once with the
  largest value of each field, `input` holds the cached and cache-written tokens, and no message content is printed.
  Test: `unit tests/metrics/test_cost.py::test_claude_counts_each_answer_once`.
- **R20.5 — Level from the contract.** GIVEN logged models and an `[own.<harness>]` table · WHEN collected · THEN a
  model one level names gets that level (`strong` reads as `verifier`), any other gets none. Test:
  `unit tests/metrics/test_cost.py::test_level_comes_from_the_own_table`.
- **R20.6 — Two places of one Qwen call.** GIVEN a session whose answers and telemetry events name the same call, and an
  event of a subagent with no answer · WHEN collected · THEN each call counts once. Test:
  `unit tests/metrics/test_cost.py::test_qwen_events_and_answers_count_each_call_once`.
- **R20.7 — A reviewing engine's log.** GIVEN a review run and the log of its engine's session · WHEN collected · THEN
  the run record counts and the session is left out with a note. Test:
  `unit tests/metrics/test_cost.py::test_review_runs_and_their_engine_logs_count_once`.
- **R20.8 — A start date.** GIVEN `--since` · WHEN collected · THEN only records dated from that day count, and the note
  says how many undated ones are left out. Test:
  `unit tests/metrics/test_cost.py::test_since_leaves_out_what_is_older_or_undated`.
- **R20.9 — What the reviews found.** GIVEN the runs of a unit with triaged, untriaged and late findings · WHEN
  `metrics review` runs · THEN it gives per unit the runs, rounds, engines, findings by severity, their decisions, the
  late and the open ones and the stamp date. Test:
  `unit tests/metrics/test_review_yield.py::test_findings_and_what_became_of_them`.
- **R20.10 — Open after a full review.** GIVEN an undecided finding of a run before a later full run · WHEN
  `metrics review` runs · THEN it is not counted as open. Test:
  `unit tests/metrics/test_review_yield.py::test_a_later_full_review_supersedes_what_waited`.
- **R20.11 — What the articles rest on.** GIVEN articles with keys, a malformed key, addresses with and without a key and
  an entry marked as not read · WHEN `metrics sources` runs · THEN it counts keys by scheme and evidence levels and lists
  the malformed keys and the addresses no key stands for. Test:
  `unit tests/metrics/test_coverage.py::test_what_the_articles_rest_on`.
- **R20.12 — Refusal, not a traceback.** GIVEN a log path that holds no log, a file that is none, an unknown harness, a
  bad date or an `--out` that exists · WHEN `metrics` runs · THEN it exits 2 with a message. Test:
  `unit tests/metrics/test_cost.py::test_refusals`.

- **R20.13 — A date in every run.** GIVEN a review started at a moment the caller passes · WHEN the driver writes
  `run.toml` · THEN `at` holds it in UTC, to the second; a run without it, as older versions wrote, loads and is stamped
  the same, and no digest, pack or stamp decision reads it. Test:
  `unit tests/review/test_driver.py::test_a_run_record_holds_when_the_review_started`.
- **R20.14 — A start date keeps dated runs.** GIVEN dated and undated review runs and `--since` · WHEN `metrics cost`
  reads them · THEN the dated ones count from that day and only the undated are left out with the note. Test:
  `unit tests/metrics/test_cost.py::test_since_keeps_the_dated_review_runs`.
- **R20.15 — Days to the stamp.** GIVEN a stamped unit whose runs all hold a date and whose stamped runs are there ·
  WHEN `metrics review` runs · THEN it gives the days from the first run to the stamp, and otherwise none. Test:
  `unit tests/metrics/test_review_yield.py::test_days_from_the_first_run_to_the_stamp`.
- **R20.16 — A failed review keeps its spend.** GIVEN a review that calls an engine and ends without a run record · WHEN
  it ends · THEN the record of `azvedi work` gets one line of kind `review` with the unit, the engines, the calls and
  the outcome, and `metrics cost` counts it as a failed run. Test:
  `unit tests/review/test_driver.py::test_a_refused_answer_leaves_its_spend`.
- **R20.17 — No spend twice, none without a call.** GIVEN a replaced engine whose calls a run record holds, and a review
  refused before any engine is called · WHEN they end · THEN neither writes a line. Test:
  `unit tests/review/test_driver.py::test_a_replaced_engine_of_a_standing_review_is_written_once`.
- **R20.18 — The line never hides the error.** GIVEN a record that cannot be written · WHEN a review fails · THEN its own
  error is reported, with a note that the line was not written. Test:
  `unit tests/review/test_driver.py::test_a_line_that_cannot_be_written_does_not_hide_the_error`.

Built: R20.1, R20.3 to R20.18 (`azvedi metrics cost|review|sources`, `azvedi review`). Not built: R20.2 (the live pilot), the learner
records, authority tiers, the rungs R0 to R5, and the writing of an escalation trigger or a rejected card by any driver:
`metrics` reads `escalation` and `rejected` of a call where the record of `azvedi work` holds them.

### R21 — The reference keeps working at every step · ADDED (azvedi §15, D-M0-SLICE) · A17.1, A17.7, A17.8

Each migration step SHALL leave the reference's commands working through shims, with outputs on an unchanged fixture
equal to the M0 baseline except the digest generation and the declared intentional deltas (route conflicts reported
instead of predecessors dropped; status output gaining derived ids), until the shim-removal step; first stamps SHALL
be tested separately on deliberately edited fixtures, and the pilot run record SHALL be defined before the first stamp;
the study plan computed for one role's track SHALL be compared with the frozen curated route, every difference carrying
its explanation (an edge, a tie-break or a missing declaration).

- **R21.1 — Baseline captured.** GIVEN the reference at the pinned commit · WHEN the baseline runs · THEN status, route
  dump, source and link outputs and per-unit legacy `rev` are stored as fixtures. Test:
  `conf tests/parity/test_reference_baseline.py::test_baseline_complete` · A17.1.
- **R21.2 — Shim parity.** GIVEN the reference using azvedi in `path` mode on an unchanged fixture · WHEN its old entry
  points run · THEN outputs equal the baseline except the digest generation and the declared deltas. Test:
  `conf tests/parity/test_reference_shims.py::test_shim_outputs_match` · A17.7.
- **R21.3 — First stamp.** GIVEN one unit re-authored to the rubric · WHEN review and stamp run · THEN the unit is
  `verified` and an edit derives `changed-after-review`. Test: `live M2` · A17.7.
- **R21.4 — Undeclared delta.** GIVEN a shim output that differs from the baseline outside the declared deltas · WHEN
  parity runs · THEN it fails naming the command and the differing part. Test:
  `conf tests/parity/test_reference_shims.py::test_undeclared_delta_fails` · A17.7.
- **R21.5 — Pilot run record first.** GIVEN the M0 pilot · WHEN the first unit is stamped · THEN a pilot run record
  defined beforehand holds, per unit, the goal, engines per level, review configuration, findings, spend by level and
  kind, wall and owner time and a defect list adjudicated independently of the reviewers compared, with review
  configurations compared on the same frozen inputs. Test: `live M3` · A17.7.
- **R21.6 — Curated route explained.** GIVEN the frozen curated route of the reference fixture and the study plan
  computed for one role's track · WHEN they are compared · THEN every difference in position is listed with its
  explanation (an edge, a tie-break or a missing declaration), and a difference with none fails naming the unit. Test:
  `conf tests/parity/test_reference_track.py::test_track_vs_curated_route_explained` · A17.8.

## Token economy

### R22 — Work runs at declared levels, mapped by the contract · ADDED (ADR 0006 D01) · A17.2, A17.5

The contract SHALL map the work levels `worker`, `author` and `verifier` to engines with model family, batch
capability and optional token budgets per kind of work; the method and templates SHALL name only levels and kinds;
a kind SHALL run at its declared starting level.

- **R22.1 — Level map.** GIVEN `[engines.worker]`, `[engines.author]`, `[engines.verifier]` in `study.toml` · WHEN it is
  parsed · THEN each kind of work (`source-search`, `quote-card`, `toc-card`, `brief`, `draft`, `apply-hunk-editorial`,
  `apply-hunk-substantive`, `orchestrate`, `outline`, `skeleton`, `review`) resolves to its default starting level's
  engine, `apply-hunk-editorial` at `worker` and `apply-hunk-substantive` at `author`. Test:
  `unit tests/contract/test_levels.py::test_kinds_resolve_to_level_engines` · A17.2.
- **R22.2 — Missing level.** GIVEN no `[engines.worker]` · WHEN it is parsed · THEN worker kinds fall back to the
  `author` engine and `check` warns that the economy is degraded, naming the level. Test:
  `unit tests/contract/test_levels.py::test_missing_worker_level_warns` · A17.2.
- **R22.3 — Reviewer level and family.** GIVEN a verifier engine of the author's family and another of a different
  family · WHEN `review` selects · THEN the different family is used (R12.1 holds at the verifier level). Test:
  `unit tests/review/test_driver.py::test_reviewer_is_verifier_level_other_family` · A17.5.

### R23 — Worker output is verified by the tool before any model reads it · ADDED (ADR 0006 D02, ADR 0002 D03) · A17.4, A17.5

A worker SHALL return a quote card as only `claim_id, key, version, locator, quote`; `cards verify` SHALL resolve the
locator to a bounded window (the named section, or ±N lines with N from the contract, default 20), accept the card
only when its normalised quote occurs exactly once in that window of the cached copy, is within the excerpt limit and
its key is well formed, and SHALL derive `context_before`, `context_after`, the span offsets and the copy's full
sha256 from the cached copy; a rejected card SHALL cost no model call; a card SHALL never carry an outcome. The tool
SHALL check every other worker output by kind: a candidate key by grammar and address status, an authoring brief by
the referential integrity of its cited unit ids, claim ids and spans, a hunk by applying only to its declared span; an
approved hunk, computed over the canonical content block by block, SHALL replace the raw line range mapped from its
canonical blocks, and its application SHALL fail when the resulting digest differs from the hunk's declared target
digest.

- **R23.1 — Verbatim quote.** GIVEN a cached copy and a card whose quote appears there with different line breaks and
  hyphenation · WHEN verified · THEN accepted. Test: `unit tests/sources/test_cards.py::test_quote_match_normalised` ·
  A17.4.
- **R23.2 — Fabricated quote.** GIVEN a card whose quote is absent from the copy · WHEN verified · THEN rejected with
  the key and locator named, and no engine is invoked. Test:
  `unit tests/sources/test_cards.py::test_absent_quote_rejected` · A17.4.
- **R23.3 — Stale copy.** GIVEN a stored card whose recorded sha256 differs from the cached copy · WHEN verified · THEN
  rejected as `evidence-changed` material. Test: `unit tests/sources/test_cards.py::test_sha_mismatch_rejected` · A17.4.
- **R23.4 — No verdict field.** GIVEN a card carrying `outcome: supports` · WHEN verified · THEN rejected: support is
  judged only at the verifier level. Test: `unit tests/sources/test_cards.py::test_card_outcome_field_refused` · A17.4.
- **R23.5 — Hunk scope.** GIVEN an editorial hunk that also changes a line outside its declared span · WHEN checked ·
  THEN the result is refused. Test: `unit tests/review/test_hunks.py::test_hunk_outside_span_refused` · A17.5.
- **R23.6 — Context from the copy.** GIVEN a worker output carrying its own `context_before` · WHEN the card is verified
  and stored · THEN its context and span offsets are those derived from the cached copy. Test:
  `unit tests/sources/test_cards.py::test_context_derived_from_copy` · A17.4.
- **R23.7 — Ambiguous quote.** GIVEN a quote that occurs twice in its window · WHEN verified · THEN rejected naming the
  key and locator. Test: `unit tests/sources/test_cards.py::test_quote_must_be_unique_in_window` · A17.4.
- **R23.8 — Outside the window.** GIVEN a quote that occurs only 40 lines from its line locator under the default
  window · WHEN verified · THEN rejected naming the key and locator. Test:
  `unit tests/sources/test_cards.py::test_quote_outside_window_rejected` · A17.4.
- **R23.9 — Full sha256.** GIVEN an accepted card · WHEN stored · THEN it records the copy's 64-hex sha256 and the span
  offsets. Test: `unit tests/sources/test_cards.py::test_card_records_full_sha256` · A17.4.
- **R23.10 — Candidate key.** GIVEN a source-search result with a malformed key · WHEN checked · THEN it is rejected
  naming the key, and no engine is invoked. Test: `unit tests/sources/test_search.py::test_malformed_candidate_rejected`
  · A17.4.
- **R23.11 — Brief integrity.** GIVEN an authoring brief item citing a claim id absent from the inventory · WHEN checked
  · THEN it is refused naming the item and the id. Test: `unit tests/review/test_briefs.py::test_brief_cites_known_ids`
  · A17.5.
- **R23.12 — Hunk applied through the block map.** GIVEN an approved hunk over the canonical blocks of a paragraph
  wrapped across several raw lines, with its declared target digest · WHEN the tool applies it · THEN it replaces the
  raw line range mapped from those blocks and the resulting digest equals the target; given a hunk whose result would
  differ from its declared target digest, the application fails naming both digests and the file is unchanged. Test:
  `unit tests/review/test_hunks.py::test_hunk_applied_through_block_map` · A17.5.

### R24 — Packs are budgeted, cache-stable, scoped by mode · ADDED (ADR 0006 D04, ADR 0002 D03, D-REVIEW-MODES) · A17.5, A17.18

`pack` SHALL assemble every model input deterministically with stable parts first and list uncarded claims; it SHALL
build the requested mode (`full`, `change`, `evidence`, `upgrade`, `editorial`, `pre-check`), a `change` pack holding
the base snapshot, tool-computed hunks over normalised content, the tool-computed impact set and the previous findings
and dispositions extracted verbatim (in a unit with an answer file, its hunks and every earlier finding only after the attempt), and a `pre-check` pack holding the unit's files, its skeleton and claim inventory,
the tool results with every check warning and only the checklist's mechanical part; it SHALL refuse a pack for a
stamped digest only in `full` or `change` mode at the same or lower independence with no new signal — a new signal
being a changed method or checklist digest, a changed bound evidence id, a finding the owner opened against the
stamped digest, or an engine of higher independence — and SHALL refuse `change` without a base snapshot. `stamp` SHALL
refuse an outcome-required row whose `access` is below the D-CARDS minimum for its claim kind.

- **R24.1 — Stable prefix.** GIVEN two units in one theme · WHEN their review packs are built · THEN both start with a
  byte-identical prefix (method, checklist, contract and theme rules). Test:
  `unit tests/review/test_pack.py::test_stable_prefix_across_units` · A17.5.
- **R24.2 — Deterministic.** GIVEN the same inputs twice · WHEN packs are built · THEN the bytes are equal. Test:
  `unit tests/review/test_pack.py::test_pack_deterministic` · A17.5.
- **R24.3 — Uncarded claims listed.** GIVEN a unit citing three keys, one without a card · WHEN its review pack is built
  · THEN the pack lists that key as uncarded. Test: `unit tests/review/test_pack.py::test_uncarded_claims_listed` ·
  A17.5.
- **R24.4 — Change scope.** GIVEN a reviewed unit, stamped or not, with a base snapshot and one edited section · WHEN a `change` pack is
  built · THEN it holds the tool-computed hunks, the impact set, the previous findings and dispositions verbatim and the
  cards of affected claims only. Test: `unit tests/review/test_pack.py::test_change_pack_scoped` · A17.5.
- **R24.5 — No re-review at the same independence.** GIVEN a unit whose current digest is stamped `cross-family` · WHEN
  a `full` pack at `cross-family` is requested with no new signal · THEN it is refused as already verified. Test:
  `unit tests/review/test_pack.py::test_stamped_digest_not_repacked` · A17.5.
- **R24.6 — Access recorded.** GIVEN a row whose evidence was read only as a card for an outcome-required formula claim
  · WHEN the stamp gate runs · THEN it refuses until the row's `access` is at least `span`. Test:
  `unit tests/review/test_stamp.py::test_formula_claim_needs_span_access` · A17.5.
- **R24.7 — Upgrade allowed.** GIVEN a unit stamped `same-family-clean` and a cross-family engine · WHEN an `upgrade`
  pack is requested · THEN it is built with the whole unit. Test:
  `unit tests/review/test_pack.py::test_upgrade_pack_built` · A17.18.
- **R24.8 — Evidence mode allowed.** GIVEN a stamped unit at an unchanged digest with `evidence-stale` · WHEN an
  `evidence` pack is requested · THEN it is built with only the affected claims, their cards and rows. Test:
  `unit tests/review/test_pack.py::test_evidence_pack_scoped` · A17.18.
- **R24.9 — Impact through `depends_on`.** GIVEN a change to premise claim P and an unchanged claim C with
  `depends_on = [P]` · WHEN the `change` pack is built · THEN its impact set holds C and the outcome, example and
  self-check sections. Test: `unit tests/review/test_pack.py::test_impact_set_follows_depends_on` · A17.5.
- **R24.10 — No base snapshot.** GIVEN a changed unit none of whose runs stored a snapshot · WHEN a `change` pack
  is requested · THEN it is refused naming `full` as the required mode. Test:
  `unit tests/review/test_pack.py::test_change_without_snapshot_refused` · A17.5.
- **R24.11 — Changed checklist is a new signal.** GIVEN a unit whose current digest is stamped `cross-family` and an
  installed method whose checklist digest differs from the one the stamp's run recorded · WHEN a `full` pack at
  `cross-family` is requested · THEN it is built, not refused. Test:
  `unit tests/review/test_pack.py::test_changed_checklist_is_new_signal` · A17.5.
- **R24.12 — Pre-check pack.** GIVEN a unit with two check warnings · WHEN a `pre-check` pack is built · THEN it holds
  the unit's files, its skeleton and claim inventory, the tool results with both warnings and only the checklist's
  mechanical part, and `stamp` refuses a run made from it. Test:
  `unit tests/review/test_pack.py::test_precheck_pack_contents` · A17.5.
- **R24.13 — Changed answer stays hidden.** GIVEN a base run and an edited `solution.md` · WHEN a `change` review runs · THEN
  no file the reviewer sees before its attempt holds the edit or names its text, and the hunk is served after the attempt.
  Test: `unit tests/review/test_pack.py::test_answer_hunk_served_after_attempt` · A17.5.
- **R24.14 — Base text from git.** GIVEN a stamped unit whose run folder is gone and whose accepted text is in an earlier
  commit · WHEN a `change` review runs · THEN the base is that text, found by its digest, and the working tree and the
  index are untouched. Test: `unit tests/review/test_pack.py::test_base_text_from_git` · A17.5.
- **R24.15 — Text that did not change.** GIVEN a unit whose digest is the one of its latest run · WHEN a `change` review is
  requested · THEN it is refused before any model call. Test:
  `unit tests/review/test_pack.py::test_change_of_unchanged_text_refused` · A17.5.
- **R24.16 — Self-check solved again only when touched.** GIVEN a unit with an answer file and a change that touches neither the answer
  files, nor the self-check part, nor a claim marked in that part (a part that is not found counts as touched) · WHEN a `change` review runs · THEN no attempt is asked for, the run records
  why, the answer is in the copy from the start, and `stamp` accepts the run. Test: `unit tests/review/test_pack.py::test_untouched_self_check_is_not_solved_again`.
- **R24.17 — Sources of the affected claims.** GIVEN a change that reaches one of two claims with different sources · WHEN a `change` pack is
  built · THEN it holds the copies for the impact set and the changed places, the index names the others as not given, and an evidence row
  that rests on one of those is sent back. Test: `unit tests/review/test_pack.py::test_change_pack_holds_only_affected_sources`.

### R25 — Escalation is on signal and budgets are reserved · ADDED (ADR 0006 D03, amended) · A17.5, A17.18

The driver SHALL start each kind at its declared level, escalate one level only on a recorded signal (tool
verification failed twice, the worker flagged uncertainty or returned nothing, the verifier rejected a card or asked
for a span the tool cannot serve — a span the tool serves is not a signal), counting retries per work item and never
escalating above `verifier`, where a second failure stops the run with a report. Before every call it SHALL reserve the
estimated input plus a capped output allowance against every declared cap (per call kind, per unit, per run, including
delegated and parallel calls) and refuse the call when the reservation does not fit; after the call it SHALL reconcile
with provider usage, recording the reservation as spend when the engine reports none, and stop with a report when a
declared budget is exhausted.

- **R25.1 — One rung.** GIVEN a quote-card task whose worker output fails verification twice · WHEN the driver continues
  · THEN it reruns at the `author` level, not `verifier`, and records the trigger. Test:
  `unit tests/review/test_escalation.py::test_escalates_one_level_on_two_failures` · A17.18.
- **R25.2 — No signal, no escalation.** GIVEN a worker output that verifies · WHEN the driver continues · THEN no higher
  level is invoked for it. Test: `unit tests/review/test_escalation.py::test_no_escalation_without_signal` · A17.18.
- **R25.3 — Budget stop.** GIVEN a declared per-unit budget and a next call whose reservation does not fit · WHEN that
  call would start · THEN the driver refuses it, stops, writes spend so far and names the budget key. Test:
  `unit tests/review/test_escalation.py::test_budget_exceeded_stops` · A17.18.
- **R25.4 — No default numbers.** GIVEN a contract without budgets · WHEN a run completes · THEN spend is recorded and
  nothing stops. Test: `unit tests/review/test_escalation.py::test_no_budget_records_only` · A17.5.
- **R25.5 — Parallel exhaustion.** GIVEN a per-run cap with room for one reservation and two parallel worker calls ·
  WHEN both are scheduled · THEN one reservation is granted and the other call is refused naming the cap. Test:
  `unit tests/review/test_escalation.py::test_parallel_reservations_bounded` · A17.18.
- **R25.6 — Usage unavailable.** GIVEN an engine that reports no usage · WHEN a call completes · THEN the reservation is
  recorded as its spend. Test: `unit tests/review/test_escalation.py::test_reservation_recorded_without_usage` · A17.5.
- **R25.7 — Verifier ceiling.** GIVEN a verifier-level work item that fails a second time · WHEN the driver continues ·
  THEN it stops the run with a report and invokes no further engine. Test:
  `unit tests/review/test_escalation.py::test_second_verifier_failure_stops` · A17.18.
- **R25.8 — A served span is not a signal.** GIVEN a verifier that asks the tool for a span of a cached copy · WHEN the
  tool serves it · THEN no escalation is recorded and the span is logged in the run. Test:
  `unit tests/review/test_escalation.py::test_served_span_not_escalation` · A17.18.
- **R25.9 — Retries per work item.** GIVEN two quote-card items, each failing verification once · WHEN the driver
  continues · THEN neither escalates, because the two failures belong to different items. Test:
  `unit tests/review/test_escalation.py::test_retries_counted_per_item` · A17.18.

## Scope

### R26 — Outline and skeleton packs: the package preamble in a clean context · ADDED (ADR 0007 D01, 0006 D02) · A17.5, A17.17

`pack outline|skeleton` SHALL assemble the package preamble, the goal and learner profile, a corpus brief the tool
assembles from unit ids, declared outcomes and digests without a model, the coverage material and the theme's additive
notes, and nothing from the orchestrator's context; the pass SHALL run in a fresh session recorded in its run; the
returned outline SHALL be parsed against the fixed schema, and every item SHALL carry `basis`.

- **R26.1 — Clean context.** GIVEN an orchestrator with a transcript of routing and worker outputs · WHEN the
  `pack outline <theme>` pass runs through the driver · THEN the pack starts with the package preamble and contains
  nothing from that transcript, and the run records a session id other than the orchestrator's. Test:
  `conf tests/review/test_pack.py::test_outline_pack_contents` · A17.17.
- **R26.2 — Goal axes.** GIVEN goal `exam` and, separately, goal `interview` · WHEN the outline pack is built · THEN it
  includes the preamble section for that goal's coverage axes. Test:
  `unit tests/review/test_pack.py::test_outline_pack_goal_axes` · A17.17.
- **R26.3 — Schema.** GIVEN an outline item without `basis` · WHEN the outline is parsed · THEN parsing fails naming the
  item id. Test: `unit tests/contract/test_outline.py::test_item_without_basis_refused` · A17.17.
- **R26.4 — Preamble shipped.** GIVEN a built wheel · WHEN its contents are listed · THEN `method/briefs/outline.md` and
  `method/briefs/skeleton.md` are present under the method version. Test:
  `conf tests/consumer/test_wheel.py::test_outline_preambles_in_wheel` · A17.17.
- **R26.5 — Tool-made corpus brief.** GIVEN a theme with three units · WHEN the outline pack's corpus brief is built ·
  THEN it lists exactly their ids, declared outcomes and digests, and no engine is invoked. Test:
  `unit tests/review/test_pack.py::test_corpus_brief_tool_made` · A17.17.
- **R26.6 — Skeleton pack.** GIVEN a unit whose theme has no accepted outline · WHEN `pack skeleton <unit>` runs ·
  THEN the pack holds the skeleton preamble, the goal and learner profile, the tool-made corpus brief and the theme's
  notes, nothing from the orchestrator's context, and asks for no outline item id. Test:
  `unit tests/review/test_pack.py::test_skeleton_pack_without_outline` · A17.5.

### R27 — Coverage is mapped by the tool · ADDED (ADR 0007 D01, D-OUTLINE-DUAL) · A17.4, A17.17, A17.11

`cards verify` SHALL verify TOC cards like quote cards. `coverage` SHALL freeze the coverage-source inventory per run
(every TOC-card entry with a stable entry id; sections the worker could not access listed `unchecked`), SHALL count an
entry as covered when an item's `basis` cites its source and locator, SHALL use similarity proposals only for entries
no item cites and only once the verifier confirms them, SHALL merge two outline passes by shared `basis` entries and
then confirmed similarity proposals, assigning ids after the merge, and SHALL report coverage gaps, memory-only items,
`unchecked` sections and disagreements. Its delivery section SHALL list accepted items with no unit (unbuilt), items
whose units are drafts or await review, and items whose units carry a reviewer-confirmed coverage of the outcome, with
the outline → unit map taken from the outline item id in each skeleton, and SHALL report a mapping made under another
outline digest as stale even when the unit files are unchanged.

- **R27.1 — TOC card verified.** GIVEN a TOC card whose entry is absent from the cached copy at its locator · WHEN
  verified · THEN rejected with the key and locator named. Test:
  `unit tests/sources/test_cards.py::test_toc_card_verified` · A17.4.
- **R27.2 — Gap.** GIVEN a TOC entry cited by no item's `basis`, without a confirmed proposal and not listed
  out-of-scope · WHEN `coverage` runs · THEN it is listed as a coverage gap. Test:
  `unit tests/sources/test_coverage.py::test_unmapped_entry_is_gap` · A17.17.
- **R27.3 — Out of scope.** GIVEN the same entry listed in `out-of-scope` with a reason · WHEN `coverage` runs · THEN it
  is not a gap. Test: `unit tests/sources/test_coverage.py::test_out_of_scope_not_gap` · A17.17.
- **R27.4 — Memory-only.** GIVEN an item whose only `basis` is `memory` · WHEN `coverage` runs · THEN it is listed as
  memory-only. Test: `unit tests/sources/test_coverage.py::test_memory_only_listed` · A17.17.
- **R27.5 — Dual-pass disagreement.** GIVEN two outline passes, one item present in only one · WHEN `coverage` runs ·
  THEN it is listed as a disagreement. Test: `unit tests/sources/test_coverage.py::test_dual_pass_disagreement` ·
  A17.17.
- **R27.6 — Basis mapping first.** GIVEN an entry whose source and locator an item's `basis` cites · WHEN `coverage`
  runs · THEN the entry maps to that item with no similarity call. Test:
  `unit tests/sources/test_coverage.py::test_basis_citation_maps_entry` · A17.17.
- **R27.7 — Unchecked sections.** GIVEN a coverage source with a section the worker could not access · WHEN `coverage`
  runs · THEN that section is listed `unchecked`, neither covered nor a gap. Test:
  `unit tests/sources/test_coverage.py::test_inaccessible_section_unchecked` · A17.17.
- **R27.8 — No cards.** GIVEN a theme with zero TOC cards · WHEN `coverage` runs · THEN every item is memory-only and
  the report states that no coverage source was checked. Test:
  `unit tests/sources/test_coverage.py::test_zero_cards_all_memory_only` · A17.17.
- **R27.9 — Merge key.** GIVEN two passes whose differently worded items cite the same TOC-card entry · WHEN merged ·
  THEN they become one item and ids are assigned after the merge. Test:
  `unit tests/sources/test_coverage.py::test_merge_by_shared_basis` · A17.17.
- **R27.10 — Stable entry ids.** GIVEN the same TOC cards in two runs · WHEN `coverage` runs twice · THEN the frozen
  inventories carry equal entry ids. Test: `unit tests/sources/test_coverage.py::test_entry_ids_stable` · A17.17.
- **R27.11 — Similarity for uncited entries.** GIVEN an entry no item cites and a similarity proposal mapping it to an
  item · WHEN `coverage` runs · THEN the mapping counts only after the verifier confirms it, and an unconfirmed one
  leaves the entry a gap. Test: `unit tests/similarity/test_coverage.py::test_similarity_only_for_uncited_confirmed` ·
  A17.11.
- **R27.12 — Delivery section.** GIVEN an accepted outline with one item without a unit, one whose unit is a draft and
  one whose unit's latest run says `coverage_confirmed` · WHEN `coverage` runs · THEN the delivery section lists
  them as unbuilt, awaiting review and reviewer-confirmed respectively. Test:
  `unit tests/sources/test_coverage.py::test_delivery_section` · A17.17.
- **R27.13 — Map from skeleton ids.** GIVEN two units whose skeletons name outline item ids · WHEN `coverage` runs ·
  THEN the outline → unit map pairs each item with the unit naming it, and no similarity call is made. Test:
  `unit tests/sources/test_coverage.py::test_outline_unit_map_from_skeleton_ids` · A17.17.
- **R27.14 — Stale mapping.** GIVEN a unit whose skeleton was cut from outline digest X, the accepted outline now at Y
  and the unit files unchanged · WHEN `coverage` runs · THEN the delivery section reports the item's mapping as stale
  under X and does not count it reviewer-confirmed (`check` raises `outline-changed` for the skeleton, R28.8). Test:
  `unit tests/sources/test_coverage.py::test_stale_mapping_reported` · A17.17.

### R28 — Accepted outlines drive the graph and plans · ADDED (ADR 0007 D01, D-OUTLINE-ACCEPT) · A17.8, A17.17

`coverage <theme> --accept` SHALL write a tool-written acceptance record next to the outline carrying the outline
digest, the coverage-report digest and the memory-only items the owner acknowledges; accepting SHALL accept items, not
prerequisite edges, which are acknowledged only through `--ack-edges all|<ids>` and otherwise stay `model-proposed`;
`all` SHALL be expanded at acceptance, the record listing every acknowledged item and edge by id; a changed outline
digest SHALL void the acceptance. Until accepted, outline items SHALL be proposals: no `gap` nodes, and
listed separately by the author plan; accepted items without a unit SHALL become `gap` nodes. `check` SHALL flag a
skeleton cut from another outline digest as `outline-changed` (informational).

- **R28.1 — Gap node.** GIVEN an accepted outline item with no unit · WHEN the graph is built · THEN it is a `gap` node.
  Test: `unit tests/graph/test_outline.py::test_unbuilt_item_is_gap` · A17.8.
- **R28.2 — Author plan ranks gaps.** GIVEN outline gaps in a theme · WHEN the author plan is built · THEN it ranks
  them. Test: `unit tests/plan/test_author.py::test_outline_gaps_ranked` · A17.8.
- **R28.3 — Unaccepted items are proposals.** GIVEN a theme whose outline is not accepted · WHEN the graph and the
  author plan are built · THEN its items are not `gap` nodes and the author plan lists them as proposals. Test:
  `unit tests/plan/test_author.py::test_unaccepted_outline_items_are_proposals` · A17.8.
- **R28.5 — Acceptance record.** GIVEN an outline and its coverage report · WHEN `coverage <theme> --accept` runs · THEN
  an acceptance record with the outline digest and the coverage-report digest is written next to the outline. Test:
  `unit tests/sources/test_coverage.py::test_accept_writes_record` · A17.17.
- **R28.6 — Outline change voids it.** GIVEN an accepted outline · WHEN one item changes · THEN the acceptance is void
  and the items are proposals again. Test:
  `unit tests/sources/test_coverage.py::test_outline_change_voids_acceptance` · A17.17.
- **R28.7 — Edges acknowledged separately.** GIVEN an accepted outline with two proposed prerequisites and
  `--ack-edges <first>` · WHEN the graph is built · THEN the first edge is acknowledged and the second stays
  `model-proposed`. Test: `unit tests/sources/test_coverage.py::test_edges_acknowledged_separately` · A17.17.
- **R28.8 — Outline changed.** GIVEN a skeleton cut from outline digest X and an outline now at Y · WHEN `check` runs ·
  THEN it reports `outline-changed` for the skeleton as information and does not fail. Test:
  `unit tests/checks/test_claims.py::test_skeleton_outline_changed_flag` · A17.17.
- **R28.9 — Unacknowledged memory-only item.** GIVEN a memory-only item for which no coverage source was found · WHEN
  the outline is accepted without `--ack-memory` naming that item · THEN the item is not accepted and does not become
  a `gap` node. Test: `unit tests/sources/test_coverage.py::test_memory_only_needs_acknowledgement` · A17.17.
- **R28.10 — `all` recorded by id.** GIVEN an accepted outline with three proposed prerequisite edges · WHEN
  `coverage <theme> --accept --ack-edges all` runs · THEN the acceptance record lists the three edge ids explicitly,
  not `all`. Test: `unit tests/sources/test_coverage.py::test_ack_all_recorded_by_id` · A17.17.

## Claims and evidence lifecycle

### R29 — The claim inventory makes the gate enumerable · ADDED (D-CLAIMS, D-UNIT-PATHS) · A17.4

`check` SHALL parse the skeleton's `[[claim]]` block (`id` ASCII, `kind`, `outcome_required`, `planned_evidence`
E1–E6, `time_sensitive`, `section` a rubric marker id, optional `depends_on` claim ids and, for a computed claim,
`execution`) and the article's `<!-- azvedi:claim <id> -->` markers, and SHALL fail an article marker with no inventory
entry, an outcome-required claim with no marker, a duplicate id, a non-ASCII id and a skeleton outline item id absent
from the accepted outline; a skeleton with no outline item id SHALL pass while its theme has no accepted outline and
SHALL be reported as unmapped; kind, `outcome_required` and `time_sensitive` SHALL be read from the inventory, never
from a sources-checked row, whose rows reference `claim_id`.

- **R29.1 — Inventory parsed.** GIVEN a brief with two `[[claim]]` entries and an article with both markers · WHEN
  `check` runs · THEN it passes and each claim carries its declared fields. Test:
  `unit tests/checks/test_articles.py::test_complete_unit_passes_without_practice_part`.
- **R29.2 — Marker without entry.** GIVEN an article marker naming an id absent from the inventory · WHEN `check` runs ·
  THEN it fails naming the id, file and line. Test: `unit tests/checks/test_articles.py::test_article_defect_fails`.
- **R29.3 — Duplicate id.** GIVEN two `[[claim]]` entries with one id · WHEN `check` runs · THEN it fails naming the id.
  Test: `unit tests/checks/test_articles.py::test_duplicate_claim_id_fails`.
- **R29.4 — Dropped planned claim (formerly R28.4).** GIVEN an outcome-required inventory claim with no marker in the
  article · WHEN `check` runs · THEN it fails naming the claim id. Test:
  `unit tests/checks/test_articles.py::test_article_defect_fails`.
- **R29.5 — Non-ASCII id.** GIVEN a claim id in Cyrillic · WHEN `check` runs · THEN it fails naming the id. Test:
  `unit tests/checks/test_articles.py::test_brief_defect_fails`.
- **R29.6 — Inventory over row.** GIVEN an inventory claim with `outcome_required = true` and a row stating another kind
  and `outcome_required = false` · WHEN the stamp gate runs · THEN it uses the inventory's values and still requires a
  `supports` row. Test: `unit tests/review/test_evidence_gate.py::test_claim_fields_from_inventory`.
- **R29.7 — Unknown outline item.** GIVEN a skeleton naming an outline item id the accepted outline does not contain;
  a skeleton with no outline item id in a theme with no accepted outline; and one with no id in a theme that has an
  accepted outline · WHEN `check` runs · THEN the first fails naming the skeleton and the id, the second passes and is
  reported as unmapped, and the third fails naming the skeleton. Test:
  `unit tests/checks/test_claims.py::test_skeleton_unknown_outline_item_fails`.
- **R29.8 — Execution record declared.** GIVEN a claim planned at E5 with no `execution` id, and another whose `execution`
  id names no `[[execution]]` record · WHEN `check` runs · THEN both fail naming the claim and, for the second, the
  id. Test: `unit tests/checks/test_articles.py::test_computed_claim_names_its_run`.
- **R29.9 — Sources of a claim.** GIVEN claims whose `sources` hold a malformed key, a key the article does not cite and
  a key it cites · WHEN `check` runs · THEN the first two fail naming the claim and the key, and the third passes. Test:
  `unit tests/checks/test_articles.py::test_claim_sources_are_cited`.
- **R29.10 — Claims without sources.** GIVEN claims planned at E1–E3 or E6 with no `sources` · WHEN `check` runs · THEN
  one note per unit names them. Test: `unit tests/checks/test_articles.py::test_claims_without_sources_are_one_note`.
- **R29.11 — Evidence that cannot be accepted.** GIVEN a required claim of kind `inference` planned at E5 · WHEN `check` runs · THEN it fails naming the
  claim, its kind and the evidence that kind allows; one planned at E6, which the gate does not accept yet, gets a note. Test:
  `unit tests/checks/test_articles.py::test_planned_evidence_must_fit_the_kind`.
- **R29.12 — Copies a review will ask for.** GIVEN a unit with a skeleton whose article cites a source, in a claim or not, without a local copy · WHEN `check`
  runs · THEN one note per unit names the keys; `lib:` keys are left out on a machine without a library. Test: `unit tests/checks/test_articles.py::test_missing_copies_are_one_note`.

### R30 — A review run is a driver record plus a validated result · ADDED (D-REVIEW-RECORD) · A17.5

A review run SHALL consist of `run.toml`, written only by the driver (run id, mode, unit id — in the `editorial`
mode the list of `(unit id, base, target)` elements — base and reviewed digests, pack and checklist digests, method
version, author engine and family — from the authoring spend record, else the contract's author-level family marked
`assumed` — reviewer engine and family, independence, session id, the adapter's declared and shown capabilities, spans
served per key, the self-check attempt record and the answer reveals with their order, E5 rerun records, the `check`
result, contamination, and a spend block giving per call the level, kind, engine, input, cached input, output,
reservation, source `reported|estimated` and escalation trigger), and `result.toml`, the reviewer's output validated
against its schema (findings, sources-checked rows, triage, hunk dispositions, `inventory_complete`, `impact_bounded`,
`coverage_confirmed` — reported, not gated —, self-check attempt, editorial class confirmation); `report.md` SHALL be
rendered from both. Sources SHALL reach the reviewer only as spans served through `pack span`, each logged, and a
row's `access` SHALL be derived from the served spans, never taken from the reviewer.

- **R30.1 — Run record.** GIVEN a completed review · WHEN the driver writes `run.toml` · THEN it carries every listed
  field and validates against its schema. Test: `unit tests/review/test_run_record.py::test_run_record_complete`.
- **R30.2 — Result off schema.** GIVEN a reviewer output without `inventory_complete` · WHEN it is ingested · THEN it is
  refused naming the field. Test: `unit tests/review/test_run_record.py::test_result_missing_field_refused`.
- **R30.3 — Access derived.** GIVEN a result row claiming `access = full` for a key of which the driver served one span
  · WHEN it is ingested · THEN the row's `access` is `span`. Test:
  `unit tests/review/test_run_record.py::test_access_derived_from_served_spans`.
- **R30.4 — Author family.** GIVEN an authoring spend record naming an engine and family, and separately none · WHEN the
  run is written · THEN the first records that engine and family, and the second the contract's author-level family
  marked `assumed`. Test: `unit tests/review/test_run_record.py::test_author_family_recorded_or_assumed`.
- **R30.5 — Span served and logged.** GIVEN a reviewer request `pack span <key> <locator>` · WHEN it is served · THEN
  `run.toml` lists that span under the key. Test: `unit tests/review/test_run_record.py::test_span_logged`.
- **R30.6 — No authoring record at a first stamp.** GIVEN a unit authored before any measurement adapter exists, with
  no authoring spend record, and a run that meets every gate condition · WHEN `stamp` runs · THEN it accepts, and the
  run and the stamp record carry the contract's author-level family marked `assumed`. Test:
  `unit tests/review/test_run_record.py::test_first_stamp_author_family_assumed`.

### R31 — The E5 rerun runs in a sandbox and is the execution of record · ADDED (azvedi §8, D-STAMP-GATE) · A17.5

The E5 rerun SHALL execute the command of the `[[execution]]` record a computed claim names (command, inputs, the
outputs it produces, a tolerance per output value — absolute or relative —, timeout, environment, network policy; one
record may serve several claims) in a temporary directory holding copies of the declared inputs, with the declared
timeout and an environment cleared except declared variables, SHALL record the declared network policy without
enforcing it, and SHALL write into the run a record of execution id, command, input digests, exit status, output
digest and each output value against its tolerance; only a record with exit status 0 within the timeout and every
output value within its tolerance SHALL pass.

- **R31.1 — Record.** GIVEN a computed claim naming a declared `[[execution]]` record · WHEN rerun · THEN the run
  holds the execution id, command, input digests, exit status, output digest, each output value against its tolerance
  and the network policy. Test:
  `unit tests/review/test_execution.py::test_rerun_record_complete`.
- **R31.2 — Copies, not originals.** GIVEN a command that writes to its input file · WHEN rerun · THEN the consumer's
  input file is unchanged. Test: `unit tests/review/test_execution.py::test_inputs_copied`.
- **R31.3 — Cleared environment.** GIVEN an undeclared variable set in the caller's environment · WHEN the rerun command
  prints its environment · THEN the variable is absent and declared ones are present. Test:
  `unit tests/review/test_execution.py::test_environment_cleared`.
- **R31.4 — Timeout.** GIVEN a command exceeding the declared timeout · WHEN rerun · THEN it is stopped, the record does
  not pass and `stamp` refuses naming the claim. Test: `unit tests/review/test_execution.py::test_timeout_fails_rerun`.
- **R31.5 — No declared record.** GIVEN a computed claim whose `execution` id names no declared record · WHEN the run
  is built · THEN no passing rerun record exists and `stamp` refuses naming the claim. Test:
  `unit tests/review/test_execution.py::test_undeclared_command_refused`.

### R32 — Evidence freshness is declared per key scheme · ADDED (D-FRESHNESS) · A17.4, A17.8

The contract SHALL declare a refresh cadence in days per key scheme (`[evidence.refresh]`); `check` SHALL fail a
`time_sensitive` claim whose key scheme has no declared cadence, time sensitivity coming only from the declared flag;
`sources refresh` SHALL refetch, a changed sha256 SHALL derive `evidence-changed`, and an elapsed cadence without a
refresh SHALL derive `evidence-stale`; a `--verified-only` plan SHALL not count an `evidence-stale` unit as verified.

- **R32.1 — Cadence required.** GIVEN a `time_sensitive` claim citing a `web:` key and no `web` cadence · WHEN `check`
  runs · THEN it fails naming the claim and the scheme. Test:
  `unit tests/checks/test_claims.py::test_time_sensitive_needs_cadence` · A17.4.
- **R32.2 — Stale.** GIVEN a stamped unit bound to a key with a 30-day cadence last refreshed 31 days earlier · WHEN
  `status` runs · THEN it reports `evidence-stale` naming the claim and key. Test:
  `unit tests/status/test_status.py::test_evidence_stale_derived` · A17.4.
- **R32.3 — Refresh changed.** GIVEN `sources refresh` fetching bytes with a new sha256 for a bound key · WHEN `status`
  runs · THEN it reports `evidence-changed` naming the claim and key. Test:
  `unit tests/sources/test_refresh.py::test_refresh_changed_sha` · A17.4.
- **R32.4 — Refresh unchanged.** GIVEN a stale key whose refresh fetches identical bytes · WHEN `status` runs · THEN the
  unit is no longer `evidence-stale`. Test: `unit tests/sources/test_refresh.py::test_refresh_same_sha_clears_stale` ·
  A17.4.
- **R32.5 — Not from wording.** GIVEN a claim whose text says "current version" and `time_sensitive = false` · WHEN
  `check` runs · THEN no cadence is required. Test:
  `unit tests/checks/test_claims.py::test_time_sensitivity_declared_only` · A17.4.
- **R32.6 — Verified-only plan.** GIVEN an `evidence-stale` unit · WHEN `plan study --verified-only` runs · THEN the
  unit is not counted as verified. Test: `unit tests/plan/test_study.py::test_evidence_stale_not_verified` · A17.8.

## Review engines

### R33 — The engine adapter is declared, shown and fails closed · ADDED (D-ENGINE-ADAPTER) · A17.5

The driver SHALL never call a model API itself: it SHALL run the adapter command the contract declares for the
engine, a plain process given the pack, the copy directory and the run directory, which writes the reviewer's output
to the run directory. The adapter SHALL declare its capabilities from the closed set `fresh_process`, `cwd_confined`,
`read_log`, `session_id` and `usage`; a declared capability SHALL be shown by its output or the run SHALL fail, and an
undeclared one SHALL count as absent. Absence SHALL fail closed: no `read_log` SHALL make contamination `unknown`, and
no `usage` SHALL record the reservation as spend, marked `estimated`. A stamp-eligible run SHALL need `fresh_process`
and `cwd_confined`; `same-family-clean` SHALL also need `read_log` and `session_id`, without which the run is
`pre-check` at most. `azvedi engines` SHALL print, for each declared engine, its capabilities and the highest
independence it can reach, and write nothing; the package SHALL ship adapter templates per supported harness with
their capabilities stated, none of them required.

- **R33.1 — Declared, not shown.** GIVEN an adapter declaring `read_log` whose run directory holds no read log after
  the run · WHEN the driver ingests the run · THEN the run fails naming the engine and `read_log`. Test:
  `unit tests/review/test_engine_adapter.py::test_declared_capability_not_shown_fails`.
- **R33.2 — No read log.** GIVEN an adapter that does not declare `read_log` · WHEN a run completes · THEN `run.toml`
  records `contaminated = unknown`. Test:
  `unit tests/review/test_engine_adapter.py::test_no_read_log_contamination_unknown`.
- **R33.3 — No usage.** GIVEN an adapter that does not declare `usage` · WHEN a call completes · THEN the spend block
  records the call's reservation as its spend with source `estimated`. Test:
  `unit tests/review/test_engine_adapter.py::test_no_usage_reservation_estimated`.
- **R33.4 — Same family without isolation records.** GIVEN a same-family engine whose adapter lacks `read_log`, and
  separately one that lacks `session_id` · WHEN `review` runs · THEN each run is `pre-check` at most and `stamp`
  refuses it. Test: `unit tests/review/test_engine_adapter.py::test_same_family_needs_read_log_and_session_id`.
- **R33.5 — Isolation for a stamp.** GIVEN a cross-family engine whose adapter lacks `fresh_process`, and separately one
  that lacks `cwd_confined` · WHEN a run completes · THEN neither run is stamp-eligible and `stamp` refuses naming the
  missing capability. Test:
  `unit tests/review/test_engine_adapter.py::test_stamp_needs_fresh_process_and_cwd_confined`.
- **R33.6 — Engines listing.** GIVEN a contract declaring two engines whose adapters state different capabilities ·
  WHEN `azvedi engines` runs · THEN it prints each engine's capabilities and the highest independence it can reach, and
  no file changes. Test: `unit tests/review/test_engine_adapter.py::test_engines_lists_capabilities_writes_nothing`.

### R34 — One library catalogue over several places · ADDED (ADR 0009) · A17.20

`azvedi library` SHALL keep one catalogue of the learner's files over any number of named places, SHALL identify a file
by its sha256 and a work by a key that does not depend on a path, SHALL write only the catalogue, its tables of contents,
the machine's configuration and cache, and SHALL never move, rename, change or delete a file of a place.

- **R34.1 — Moved file.** GIVEN an accepted work whose file was moved to another folder · WHEN `library update --write`
  runs · THEN only `at` changes and the key stays. Test: `unit tests/library/test_library_update.py::test_moved_file_keeps_key`.
- **R34.2 — New file.** GIVEN a file with an unknown sha256 · WHEN `library update --write` runs · THEN a `proposed` work
  with a unique ASCII key appears. Test: `unit tests/library/test_library_update.py::test_new_file_is_proposed`.
- **R34.3 — Preview.** GIVEN any change on disk · WHEN `library update` runs without `--write` · THEN it reports the
  change and no file is written but the cache. Test: `unit tests/library/test_library_update.py::test_preview_writes_nothing`.
- **R34.4 — Absent place.** GIVEN a place whose folder is absent, and separately one that holds no book · WHEN `library
  update --write` runs · THEN its rows are unchanged and a note names the place. Test:
  `unit tests/library/test_library_update.py::test_absent_place_keeps_rows`.
- **R34.5 — Replaced file.** GIVEN other bytes at a listed path · WHEN `library update --write` runs · THEN the new file
  joins the same work and the work returns to `proposed`. Test:
  `unit tests/library/test_library_update.py::test_replaced_file_reopens_work`.
- **R34.6 — Human fields.** GIVEN an accepted work whose metadata differs from the file's · WHEN `library update --write`
  runs · THEN its human fields are unchanged. Test: `unit tests/library/test_library_update.py::test_accepted_fields_kept`.
- **R34.7 — Duplicates.** GIVEN two copies in one place, two formats with a common ISBN and similar titles, and two
  unrelated books with a common ISBN · WHEN `library duplicates` runs · THEN the first two pairs are reported with their
  signal and the third is not. Test: `unit tests/library/test_duplicates.py::test_signals`.
- **R34.8 — Folder hint.** GIVEN a work whose main topic, the first of its list, belongs to one folder of the place and whose
  other topics belong to another · WHEN `library hints` runs · THEN it names the folder of the main topic; between folders
  that hold the main topic, the one that shares more topics. Test: `unit tests/library/test_hints.py::test_better_folder`.
- **R34.9 — Consistency.** GIVEN a file row naming an unknown work, a duplicate key or old key, an undeclared topic or a
  file with no copy left · WHEN `library check` runs · THEN each is reported and the command exits 1. Test:
  `unit tests/library/test_catalogue.py::test_check_reports_inconsistencies`.
- **R34.10 — No command from the catalogue.** GIVEN a catalogue with a command field · WHEN it is loaded · THEN it is
  refused. Test: `unit tests/library/test_catalogue.py::test_command_in_catalogue_refused`.

- **R34.11 — Find.** GIVEN words that occur together in a work's title, authors and topics, and separately in one heading
  of its table of contents · WHEN `library find` runs with them · THEN the work is listed, and the heading with its file
  and page. Test: `unit tests/library/test_find.py::test_title_and_heading`.

- **R34.12 — Index once.** GIVEN two listed files, one of them already indexed · WHEN `library index` runs · THEN only the other
  is read, and a failure on one file leaves the rest indexed. Test: `unit tests/library/test_text.py::test_index_is_incremental`.
- **R34.13 — Page hit.** GIVEN an indexed file with the words on one page only · WHEN `library find` runs with them · THEN the
  page number and a fragment are printed. Test: `unit tests/library/test_text.py::test_find_names_page`.
- **R34.14 — Read pages.** GIVEN an indexed work · WHEN `library read KEY --pages 2-3` runs · THEN exactly these pages are printed
  with their numbers and the file's sha256. Test: `unit tests/library/test_text.py::test_read_pages`.
- **R34.15 — Index again.** GIVEN an indexed file · WHEN `library index --again --work KEY` runs · THEN its pages are replaced; when
  the extraction fails, the old pages stay. Test: `unit tests/library/test_text.py::test_index_again_replaces_the_text`,
  `::test_index_again_failure_keeps_the_old_pages`.
- **R34.16 — Next copy.** GIVEN a file with two copies, the first one altered · WHEN `library index` runs · THEN the second is
  read; when both are altered, the failure names both. Test: `unit tests/library/test_text.py::test_index_tries_the_next_copy`,
  `::test_index_fails_when_every_copy_differs`.
- **R34.17 — Too general.** GIVEN two works that hold the word, one with `general = true` · WHEN `library find --limit 1` runs ·
  THEN the unmarked one is shown; `list --general` lists the marked one, and `update --write` keeps the mark of a moved or
  replaced file. Test: `unit tests/library/test_text.py::test_find_puts_general_last`,
  `unit tests/library/test_commands.py::test_list_general`, `unit tests/library/test_library_update.py::test_general_survives_update`.

### R35 — A review says which round it is · ADDED (ADR 0001 D08) · A17.5

`review` SHALL count the unit's runs since its last stamped run and SHALL name the round of a repeated run; at
`review.max_rounds` and beyond it SHALL point to the stopping rule and still run.

- **R35.1 — Last round.** GIVEN a unit with three unstamped runs and the default limit · WHEN `review` runs · THEN it
  prints that this is round 3 of 3 and where the stopping rule is. Test:
  `unit tests/review/test_driver.py::test_last_round_is_named`.
- **R35.2 — First run.** GIVEN a unit whose last run is stamped · WHEN `review` runs · THEN no round is printed. Test:
  `unit tests/review/test_driver.py::test_count_restarts_after_stamp`.

### R36 — Skills are registered as stubs that point to one source · ADDED (ADR 0005 D08) · A17.10

`init` and `sync` SHALL write, for each provider of `[attach].providers`, one marked stub per skill of the package: the
source's frontmatter and a pointer to the source; SHALL refuse to replace a file without the mark; and `sync --check` SHALL
write nothing and exit 1 on drift. `init` SHALL create `study.toml` only when it is absent. R19 adds the block, the record and `verify`.

- **R36.1 — Written and checked.** GIVEN an attached project whose contract has no `[attach]` · WHEN `sync`, then `sync --check` run · THEN every skill
  has a stub for `claude` and `agents` and the check is clean. Test:
  `unit tests/attach/test_skills.py::test_sync_then_check_clean`.
- **R36.2 — Drift.** GIVEN a stub edited by hand · WHEN `sync --check` runs · THEN it exits 1 naming the file and changes nothing.
  Test: `unit tests/attach/test_skills.py::test_drift_is_reported`.
- **R36.3 — Foreign file.** GIVEN a file without the mark at a stub's path · WHEN `sync` runs · THEN it is refused and nothing
  is written. Test: `unit tests/attach/test_skills.py::test_foreign_file_refused`.
- **R36.4 — Stale stub.** GIVEN a marked stub of a skill the package no longer ships, or of a provider no longer declared ·
  WHEN `sync --check`, then `sync` run · THEN the check names it, and `sync` removes that file and no other. Test:
  `unit tests/attach/test_skills.py::test_stale_stub_removed`.
- **R36.5 — Init.** GIVEN a folder without `study.toml`, and separately one that has it · WHEN `init` runs · THEN the first gets a
  valid contract and the stubs, the second keeps its contract byte for byte and gets the stubs. Test:
  `unit tests/attach/test_init.py::test_init_creates_contract_once`.
- **R36.6 — Source found.** GIVEN the wheel built from this repository, and separately an editable install · WHEN `azvedi path`
  runs · THEN the printed folder holds `skills/<name>/SKILL.md` for every stub. Test:
  `unit tests/attach/test_path.py::test_sources_reachable`.

### R37 — A `lib:` key resolves through the catalogue · ADDED (ADR 0009 D02) · A17.20

`check` and `review` SHALL resolve `lib:<key>`, `lib:<key>@<format>` and old keys through the machine's catalogue, SHALL
compare the file's sha256 with the catalogue before using it, and SHALL report the keys as skipped where no catalogue is configured.

- **R37.1 — Old key.** GIVEN an article citing an old key · WHEN `review` prepares its copies · THEN the file of that key serves, with
  its sha256. Test: `unit tests/sources/test_library.py::test_old_library_key_resolves`.
- **R37.2 — Unknown key.** GIVEN a configured catalogue and a `lib:` key it does not hold · WHEN `check` runs · THEN it is an error
  naming file and line. Test: `unit tests/checks/test_library_keys.py::test_unknown_key_reported`.
- **R37.3 — No catalogue.** GIVEN no machine file · WHEN `check` runs · THEN `lib:` keys are counted as skipped and do not fail.
  Test: `unit tests/checks/test_library_keys.py::test_skipped_without_catalogue`.
- **R37.4 — Changed file.** GIVEN a file whose bytes differ from the catalogue · WHEN `review` prepares its copies · THEN it refuses
  naming the key. Test: `unit tests/sources/test_library.py::test_changed_library_file_refused`.
- **R37.5 — Proposed work.** GIVEN a citation of a work that is still `proposed` · WHEN `check` runs · THEN it prints a note that the
  key may change. Test: `unit tests/checks/test_library_keys.py::test_proposed_key_noted`.

### R38 — Source copies gathered with the learner · ADDED (sources-with-user design) · A17.21

`sources todo` SHALL list the cited keys that still need a copy or a reading, SHALL write nothing; `sources mark` SHALL record the
state of a key beside the manifest; `sources add` SHALL copy a file beside the manifest and add its row, and SHALL never
overwrite a file that holds other bytes.

- **R38.1 — List.** GIVEN a key cited in five units with no copy · WHEN `sources todo` runs · THEN one line gives its state, key,
  address and at most three places with the number of the others. Test:
  `unit tests/sources/test_sources.py::test_todo_prints_the_key_and_at_most_three_places`.
- **R38.2 — Old copy kept.** GIVEN a registered copy · WHEN `sources add --replace` brings other bytes · THEN the row names the new
  file and the old file keeps its bytes. Test:
  `unit tests/sources/test_sources.py::test_add_never_overwrites_a_file_with_other_bytes`.
- **R38.3 — Read needs a copy.** GIVEN a key without a received copy · WHEN `sources mark --read` runs · THEN it is refused naming the
  state. Test: `unit tests/sources/test_sources.py::test_mark_read_requires_a_received_copy`.
- **R38.4 — Letter case.** GIVEN one key cited in two spellings that differ in case · WHEN `todo`, `mark` and `add` run · THEN it is one
  entry. Test: `unit tests/sources/test_sources.py::test_case_insensitive_keys`.

### R39 — The status in machine-readable form · ADDED (azvedi §12) · A17.13

`status --json` SHALL print one JSON document that a reader can show without parsing any article: for every chosen unit its id,
kind, article, heading, own files, derived state, the state its line declares, the reason when the two differ, the stamp and
the children count. It SHALL be the same derivation as the text output, SHALL write nothing, and SHALL not lose a line that
says `verified` without a stamp: such a unit has the state `draft`, `declared = "verified"` and the reason `no-stamp`.

- **R39.1 — One derivation.** GIVEN a tree with units in different states · WHEN `status` and `status --json` run · THEN the ids, their
  order and the states are equal. Test: `unit tests/status/test_status_json.py::test_json_equals_text`.
- **R39.2 — Stamped unit.** GIVEN a stamped unit, and separately the same unit edited afterwards · WHEN `status --json` runs · THEN both
  carry the stamp's run, date, reviewer, model, effort, independence and the path of the review file, the report path only while the
  run folder is there, and the second the state `changed-after-review`. Test:
  `unit tests/status/test_status_json.py::test_stamp_fields`.
- **R39.3 — Mark of another tool.** GIVEN a status line that says `verified` with a date and a report but without an azvedi stamp ·
  WHEN `status --json` runs · THEN the entry has the reason `no-stamp` and the line's text as written. Test:
  `unit tests/status/test_status_json.py::test_line_without_stamp`.
- **R39.4 — Children.** GIVEN a stamped section with one of two children verified · WHEN `status --json` runs · THEN its state is `draft`,
  the reason `children` and the count `1` of `2`. Test: `unit tests/status/test_status_json.py::test_children`.
- **R39.5 — Files of a unit.** GIVEN a unit with a plan, `solution.md` and a module · WHEN `status --json` runs · THEN its `README.toml` is named
  separately and the others are listed; a file of a descendant unit is not listed. Test:
  `unit tests/status/test_status_json.py::test_files`.
- **R39.6 — Broken record.** GIVEN a review file that cannot be read or was edited by hand · WHEN `status` and `status --json` run ·
  THEN the unit is `draft` with the reason `broken-record` and the other units keep their states. Test: `unit tests/status/test_status_json.py::test_broken_record`.

### R40 — A hook holds the main session to its role · ADDED (ADR 0006 D05) · A17.22

Where the contract's `[delegation].mode` is `remind` or `enforce`, `init` and `sync` SHALL register `azvedi hook delegation` in the
settings of the harness, SHALL keep every other entry, and with the mode `off` SHALL remove only their own. The hook SHALL act on the main
session only, SHALL name the level that should do the work with the project's agent or model for it, and SHALL let the call
through when it fails itself.

- **R40.1 — Unit edit.** GIVEN `enforce` · WHEN the main session changes more than ten lines of a unit's article, code or chart ·
  THEN the call is denied with the way to hand it over; ten lines pass; with `remind` the call passes with the same text. Test:
  `unit tests/attach/test_delegation.py::test_unit_edit`.
- **R40.2 — Small edits add up.** GIVEN `enforce` · WHEN the lines changed in units since the last delegation exceed thirty · THEN the next
  small edit is denied. Test: `unit tests/attach/test_delegation.py::test_small_edits_add_up`.
- **R40.3 — Shell write.** GIVEN `enforce` · WHEN a shell command redirects into, or edits in place, a file of a unit · THEN it is denied; a
  command that only reads or runs that file passes. Test: `unit tests/attach/test_delegation.py::test_shell_write`.
- **R40.4 — What stays with the main session.** GIVEN `enforce` · WHEN it writes the unit's `README.toml`, a file outside every unit, or a file the unit's
  digest leaves out · THEN the call passes. Test: `unit tests/attach/test_delegation.py::test_allowed_files`.
- **R40.5 — Long reading.** GIVEN reads that pass the first and then the second bound since the last delegation · WHEN the next read
  comes · THEN it gets one reminder, then one request to confirm; a delegation starts the count again. Test:
  `unit tests/attach/test_delegation.py::test_reading_bounds`.
- **R40.6 — Subagent.** GIVEN a call made inside a subagent · WHEN the hook runs · THEN it prints nothing and counts nothing. Test:
  `unit tests/attach/test_delegation.py::test_subagent_is_exempt`.
- **R40.7 — Session start.** GIVEN any start, also after compaction · WHEN the hook runs · THEN it prints the roles in at most 1200
  characters. Test: `unit tests/attach/test_delegation.py::test_session_start`.
- **R40.8 — Failure.** GIVEN a broken contract or input · WHEN the hook runs · THEN it exits 0, decides nothing and says so once on
  stderr. Test: `unit tests/attach/test_delegation.py::test_failure_lets_through`.
- **R40.9 — Settings.** GIVEN a settings file with other hooks and keys · WHEN `sync` runs with `enforce`, again, then with `off` · THEN the
  second run changes nothing and the last leaves the other entries as they were; `sync --check` reports drift; a file that is not
  a JSON object is refused and kept. Test: `unit tests/attach/test_hooks.py::test_settings_round_trip`.

### R41 — The data file beside the article keeps what stays of a review · ADDED (ADR 0001 D09) · A17.5

`stamp` SHALL write `<article name without .md>.toml` beside the article (`README.md` has `README.toml`), the
data file of the article. Its table `[review]` SHALL hold the date, the digest and its basis,
the covered paths, the run id, the number of rounds, the method version and checklist digest, the independence, the author's
family, the reviewer's engine, family, model, level and effort, the runs the stamp stands on, the evidence of every accepted claim with key, locator and
source sha256, the rejected remarks with their reasons, the deferred remarks, and a checksum of the rest of the table. Only the tool SHALL
write `[review]`; it SHALL leave every other top-level table as it is, and the checksum SHALL not cover them. The data file of an article SHALL never be a covered file, of its
unit or of another one in the same folder; any other TOML file stays covered. Runs SHALL be kept under `[review].runs`, by default
`.azvedi/reviews`; a runs folder the driver creates SHALL hold a `.gitignore` that ignores all of it.

- **R41.1 — Written at the stamp.** GIVEN an accepted run · WHEN `stamp` runs · THEN the review file holds every listed field
  and validates against its schema, and the run folder gains nothing. Test:
  `unit tests/review/test_review_file.py::test_stamp_writes_review_file`.
- **R41.2 — Enough by itself.** GIVEN a stamped unit whose run folder is deleted · WHEN `status` and `status --json` run · THEN
  both give `verified` with the reviewer and the kind of review. Test:
  `unit tests/review/test_review_file.py::test_status_needs_no_run_folder`.
- **R41.3 — Outside the digest.** GIVEN a unit · WHEN a review file appears or changes · THEN the digest and the review copy stay
  as they were. Test: `unit tests/status/test_digest.py::test_review_file_is_not_covered`.
- **R41.4 — Edited by hand.** GIVEN a review file with one changed value · WHEN `check` and `status` run · THEN `check` fails
  naming the file, and `status` gives `draft` with the reason. Test:
  `unit tests/review/test_review_file.py::test_hand_edit_is_reported`.
- **R41.10 — Never written over blindly.** GIVEN a data file that is not valid TOML · WHEN `stamp` runs · THEN it refuses and the file
  stays as it was. Test: `unit tests/review/test_review_file.py::test_broken_file_is_not_overwritten`.
- **R41.5 — Remarks kept.** GIVEN a run with a rejected, a deferred and an untriaged minor finding · WHEN `stamp` runs · THEN the
  file lists the first as rejected with its reason and the other two as deferred. Test:
  `unit tests/review/test_review_file.py::test_remarks_are_kept`.
- **R41.6 — Carried to the next stamp.** GIVEN a stamped unit with kept remarks · WHEN a later run is stamped · THEN the new file
  still lists them. Test: `unit tests/review/test_review_file.py::test_remarks_are_carried_over`.
- **R41.11 — Obsolete remark.** GIVEN a stamped unit with two kept remarks and a change run that answers `obsolete` on one ·
  WHEN that run is stamped · THEN the new file keeps only the other. Test:
  `unit tests/review/test_review_file.py::test_obsolete_remark_is_dropped` · A17.5.
- **R41.12 — Plan in the data file.** GIVEN a `README.toml` with `[plan]` · WHEN `check` runs · THEN it reads the plan there; a `brief.md` beside it is
  noted as no longer read; without `[plan]` a `brief.md` is an error that says to move it. Test:
  `unit tests/checks/test_run.py::test_plan_is_read_from_the_data_file`.
- **R41.13 — What the digest takes.** GIVEN a stamped unit · WHEN a comment of `[plan]` or anything of `[review]` changes · THEN the digest stays; when a claim
  changes · THEN the unit is changed after review. Test:
  `unit tests/status/test_digest.py::test_digest_takes_the_values_of_the_plan`, `unit tests/review/test_chain.py::test_a_comment_in_the_plan_is_no_hunk`.
- **R41.14 — Each writer its table.** GIVEN a `[plan]` with comments · WHEN `stamp` writes `[review]` · THEN the text of `[plan]` stays byte for byte. Test:
  `unit tests/review/test_stamp.py::test_stamp_leaves_the_plan_byte_for_byte`, `::test_a_repeated_stamp_keeps_what_follows_the_review`.
- **R41.15 — Runs listed.** GIVEN a full review and change reviews after it · WHEN the last one is stamped · THEN `[[review.runs]]` lists every run of the chain, oldest
  first, with its mode, engine, model and effort; a chain that starts with a stamp takes over that stamp's list, or its run without a mode when it has none. Test:
  `unit tests/review/test_review_file.py::test_stamp_lists_the_runs_it_stands_on`, `::test_a_stamp_without_the_list_gives_its_own_run`.
- **R41.16 — A decision that holds.** GIVEN a rejected or deferred finding the change review did not answer · WHEN the report is written · THEN it says that the earlier
  decision stands and which; no new decision is needed for the stamp. Test:
  `unit tests/review/test_review_file.py::test_report_says_an_earlier_decision_stands`.
- **R41.9 — Other tables.** GIVEN a data file with a top-level table besides `[review]` · WHEN `stamp` and `restamp --basis` run, and
  when that table changes · THEN its values stay, and the unit stays `verified` with `check` green. Test:
  `unit tests/review/test_review_file.py::test_other_tables_are_kept`.
- **R41.7 — Runs out of git.** GIVEN a project without a runs folder · WHEN `review` runs · THEN the run lies in
  `.azvedi/reviews/` and git ignores it; an existing runs folder gets no `.gitignore`. Test:
  `unit tests/review/test_driver.py::test_runs_folder_ignores_itself`.
- **R41.8 — Moved unit.** GIVEN a stamped unit whose folder is moved with its review file · WHEN `status` runs · THEN it stays
  `verified`. Test: `unit tests/review/test_review_file.py::test_stamp_moves_with_the_unit`.

### R42 — Numbered citations · ADDED (D-CITE-FORM, D-CITE-OLD) · A17.4

For a unit with a skeleton whose `sources` part holds a numbered list, `check` SHALL compare the references `[N]` and
`[N, place]` of the article and its Markdown answer files with the list, and SHALL fail each mismatch below. Text in code
or a comment, a link, and a bracket whose second part is a number or a single letter SHALL NOT count as a reference.

- **R42.1 — Number with no entry.** GIVEN a list of two sources and `[3]` in the article or an answer file · WHEN `check` runs
  · THEN it fails naming the number, the file and the line. Test:
  `unit tests/checks/test_citations.py::test_a_reference_to_no_entry_fails`.
- **R42.2 — Unused entry.** GIVEN an entry no reference uses · WHEN `check` runs · THEN it fails naming the number. Test:
  `unit tests/checks/test_citations.py::test_an_entry_no_reference_uses_fails`.
- **R42.3 — List order.** GIVEN a list numbered 1, 3 · WHEN `check` runs · THEN it fails. Test:
  `unit tests/checks/test_citations.py::test_entries_must_be_numbered_in_order`.
- **R42.4 — One source, one number.** GIVEN two entries with one key, in any letter case · WHEN `check` runs · THEN it fails naming
  the key. Test:
  `unit tests/checks/test_citations.py::test_one_key_may_be_the_first_key_of_one_entry_only`.
- **R42.5 — Claim and its source.** GIVEN a claim whose `sources` name a key and whose text refers to no entry with it · WHEN
  `check` runs · THEN it fails naming the claim and the key. Test:
  `unit tests/checks/test_citations.py::test_a_claim_text_must_cite_its_entry`.
- **R42.6 — Not a reference.** GIVEN `[1, 3]`, `[0, T]`, `[1](#a)` and `x[1]` in a code span · WHEN `check` runs · THEN none counts. Test:
  `unit tests/checks/test_citations.py::test_what_is_no_reference`.
- **R42.9 — Before a colon.** GIVEN `see [3]:` or `[3, p. 7]:` in a line · WHEN `check` runs · THEN it counts as a reference; `[3]:` that begins a line is a link definition and does not.
  Test: `unit tests/checks/test_citations.py::test_what_counts_as_a_reference`, `unit tests/checks/test_citations.py::test_what_is_no_reference`.
- **R42.7 — Older article.** GIVEN an article that cites keys without a numbered list · WHEN `check` runs · THEN it gives one note and
  no error. Test:
  `unit tests/checks/test_citations.py::test_a_cited_key_without_a_list_is_one_note`.
- **R42.8 — Entry without a key.** GIVEN an entry with no key in backticks · WHEN `check` runs · THEN a note names its number. Test:
  `unit tests/checks/test_citations.py::test_an_entry_without_a_key_is_a_note`.

### R43 — Sources nobody read are kept and marked · ADDED (D-SRC-WINDOW, D-SRC-LABEL, D-SRC-INDIRECT) · A17.21

`[labels].unverified` and `[labels].indirect` are the words an article writes for a source that was not read, or is known at second
hand. `check` SHALL compare them in the text and in the list and SHALL fail a required claim that refers to labelled entries only;
a review SHALL not ask for copies of labelled sources and SHALL tell the reviewer that they support nothing.

- **R43.1 — Label in both places.** GIVEN `[2, not verified]` and an entry 2 without the label, or a labelled entry referred to with a page or
  with a bare `[2]` · WHEN `check` runs · THEN it fails naming the number. A mark follows a label: an entry or a place that starts with "Indirect inference" is not labelled.
  Tests: `unit tests/checks/test_citations.py::test_a_label_must_be_in_both_places`, `::test_a_title_that_starts_with_the_label_word_is_no_label`.
- **R43.2 — Required claim.** GIVEN a required claim whose only references carry a label · WHEN `check` runs · THEN it fails naming the claim; with one
  more reference to a source that was read it passes. Test: `unit tests/checks/test_citations.py::test_a_required_claim_needs_a_source_that_was_read`.
- **R43.3 — How many wait.** GIVEN two labelled entries · WHEN `check` runs · THEN one note per unit counts them; an entry whose copy is recorded as
  read is named as ready to lose its label. Test: `unit tests/checks/test_citations.py::test_labelled_entries_are_one_note`.
- **R43.4 — Review without the copy.** GIVEN a labelled source and suggested reading outside the numbered list, neither with a copy · WHEN `review`
  runs · THEN it does not refuse for them, and the source index calls the labelled one not verified. The source that quotes an
  indirect one keeps the standing of its own entry. Tests: `unit tests/review/test_driver.py::test_review_keeps_a_labelled_source_without_a_copy`,
  `::test_evidence_rows_on_a_labelled_key_go_to_retry`, `unit tests/checks/test_citations.py::test_the_source_that_quotes_an_indirect_one_keeps_its_own_standing`.
- **R43.5 — Recorded, not cited.** GIVEN a key marked `needs-human` that no article cites · WHEN `sources todo` runs for the whole project · THEN it is listed as
  not cited; one whose copy was read is left out. Test: `unit tests/sources/test_sources.py::test_todo_lists_recorded_keys_no_article_cites`.
- **R43.6 — Window of the project.** GIVEN `[sources].browser` · WHEN the contract is parsed · THEN it carries the name, and an empty one by
  default; `sources todo` ends with the name when a source needs the learner. Tests: `unit tests/contract/test_contract.py::test_browser_defaults_to_empty_and_carries_a_name`,
  `unit tests/sources/test_sources.py::test_todo_names_the_browser_window_when_a_source_waits`.

### R44 — From an entry to the source · ADDED (D-LINK-WEB, D-LINK-LOCAL) · A17.21

`check` SHALL note the entries of a numbered list without a link to an address. azvedi SHALL find a local copy by its key and SHALL never
ask for a path to it in an article.

- **R44.1 — Entry without a link.** GIVEN a numbered list with one entry linked as `[Title](https://…)`, one with `<https://…>`, one with a `doi:`
  key and no link and one with a `lib:` key and no link · WHEN `check` runs · THEN one note names the last two, with the address built from the
  `doi:` key; for `lib:` and `wiki:` no address is invented. Test:
  `unit tests/checks/test_citations.py::test_entries_without_a_link_are_one_note`.
- **R44.2 — Open a copy.** GIVEN a key with a registered copy, or a library book with a file here · WHEN `sources open KEY` runs · THEN it prints the
  file's `file://` address and asks the system to open it; with `--print` it only prints. Test:
  `unit tests/sources/test_sources.py::test_open_prints_and_opens_the_copy`.
- **R44.3 — No copy here.** GIVEN a key without a copy · WHEN `sources open KEY` runs · THEN it opens nothing, prints the address when the key gives
  one and exits non-zero. Test: `unit tests/sources/test_sources.py::test_open_without_a_copy_names_the_address`.
- **R44.4 — List for a reader.** GIVEN a unit with a numbered list · WHEN `sources links UNIT --json` runs · THEN each entry has its number, key,
  title, address and the copy's path or null, and a copy that differs from its record gives null and a reason. Test:
  `unit tests/sources/test_sources.py::test_links_list_the_entries_of_a_unit`.

### R45 — A reviewer gets the project's rules · ADDED (D-RULES-LAYERS, ADR 0005 D09) · A17.5

`[review].rules` SHALL list the rule files a review puts into the reviewer's copy. `{theme}` in a path stands for the first folder of the unit. The
reviewer SHALL be told that they are requirements on the article, that the stricter rule wins, that a breach of a rule marked `[major]` is `major`
(D-RULES-SEVERITY, ADR 0005 D10), and that they never change the form of the answer.

- **R45.1 — In the copy.** GIVEN `rules = ["_rules/review.md", "_rules/{theme}.md"]` and a unit of the theme `ds` · WHEN `review` runs · THEN `rules/` of the copy
  holds both files, the prompt names them and the mark `[major]`, and the run record keeps the path and sha256 of each. Test:
  `unit tests/review/test_rules.py::test_rules_reach_the_reviewer`.
- **R45.2 — Missing file.** GIVEN a listed path without `{theme}` that does not exist, is outside the project or is no UTF-8 text · WHEN `check` runs · THEN it fails naming
  it. A `{theme}` path without a file for some theme is no error. Test:
  `unit tests/checks/test_rules_check.py::test_a_missing_rule_file_fails_check`, `::test_a_theme_rule_without_a_file_is_no_error`.
- **R45.3 — None declared.** GIVEN no `rules` · WHEN `review` runs · THEN the copy and the prompt are as before. Test:
  `unit tests/review/test_rules.py::test_no_rules_change_nothing`.

### R46 — A review whose engine cannot be reached goes to the next one · ADDED (D-WORK-TABLE, D-REVIEW-FALLBACK, ADR 0006 D06) · A17.22

First step of `[work]`: the kind `review` only. `[work].review` SHALL list engines in the order to try them, each `engine[:model][@effort]`, where `engine`
is a name of `[engines]`, whose family and level hold for it. Without the list the order is that of `[engines]`. A file `work.toml` in azvedi's folder of the user's configuration
SHALL replace the list on that machine. R12.11 holds for an engine named with `--engine` and for a failure that is not of access.

- **R46.1 — Next engine.** GIVEN two verifier-level engines of other families than the author and the first one out of reach · WHEN `review` runs · THEN the second
  reviews from the beginning, the replacement and its reason are printed, and the run record keeps both. Test:
  `unit tests/review/test_work.py::test_next_engine`.
- **R46.2 — Who may replace.** GIVEN a next engine of the author's family, of the `worker` level or without a level · WHEN the first is out of reach · THEN it is passed
  over, and when none is left the review stops naming each engine and its reason. Test:
  `unit tests/review/test_work.py::test_who_may_replace`.
- **R46.3 — Only access.** GIVEN an engine that fails for another reason or answers in a wrong form, or one named with `--engine` that is out of reach · WHEN `review` runs · THEN
  it stops and no other engine starts. Test:
  `unit tests/review/test_work.py::test_only_access`.
- **R46.4 — Remembered.** GIVEN an engine out of reach · WHEN `review` runs again within `[work].retry_minutes`, 30 by default, or before the time the engine named · THEN it is not
  called; after that it is tried again, and a success forgets the failure. An engine named with `--engine` is always tried. Test:
  `unit tests/review/test_work.py::test_remembered`.
- **R46.5 — Machine first.** GIVEN `work.toml` on the machine with a `review` list · WHEN `review` runs · THEN that list decides; an unknown engine or a malformed entry in
  either place is an error naming the file. Test:
  `unit tests/review/test_work.py::test_machine_first`.

### R47 — Code that fails stops the review before the engine · ADDED (measurements, run 44) · A17.5

A review SHALL start its engine only after every execution it reran ended with status 0. It narrows R31 for the rerun in the project itself, until the
sandbox is built.

- **R47.1 — Stops.** GIVEN an execution that ends with another status, runs out of time or cannot start · WHEN `review` runs in any mode · THEN it stops naming the
  execution, its command, the status and the end of its output; no engine is called, no run folder is made and no engine counts as out of reach. Test:
  `unit tests/review/test_driver.py::test_a_failed_rerun_stops_the_review`.
- **R47.2 — uv's environment.** GIVEN `UV_PROJECT_ENVIRONMENT` or `UV_NO_SYNC` set by the caller · WHEN the code is rerun · THEN they reach it; any other variable outside the
  short list, `UV_PUBLISH_TOKEN` included, does not. Test: `unit tests/review/test_rerun.py::test_only_named_variables_reach_the_code`.
- **R47.3 — Unreadable copy.** GIVEN a cited PDF from which `sources.pdf_text` gets no text · WHEN `review` runs · THEN it stops naming the key before the code is run and before any engine
  is called. Test: `unit tests/review/test_driver.py::test_an_unreadable_pdf_stops_the_review_before_the_code`.
- **R47.4 — One start per command.** GIVEN several executions of a unit whose commands are equal after `shlex.split` · WHEN `review` or `check --run` runs them · THEN the command starts
  once, a failed or timed-out one included, and each execution reports the shared status and text against its own expected numbers; nothing is kept for another unit or a later run. Test:
  `unit tests/review/test_rerun.py::test_equal_commands_start_once`, `unit tests/checks/test_executions.py::test_equal_commands_of_a_unit_start_once`.

### R48 — A plan for an article that is already written · ADDED (D-PLAN-OLD, ADR 0001 D14) · A17.5

`azvedi new UNIT --plan` SHALL write the unit's data file with the empty `[plan]` of the template beside an existing article and SHALL change nothing else.

- **R48.1 — Beside the article.** GIVEN an article without a data file · WHEN `new UNIT --plan` runs · THEN the data file is created, no other file is created or
  changed, and `--title` is not asked for. Test: `unit tests/test_scaffold.py::test_a_plan_beside_an_article`.
- **R48.2 — Refused.** GIVEN no article at that path, or a data file already there · WHEN `new UNIT --plan` runs · THEN it writes nothing, names the reason and exits
  non-zero. Test: `unit tests/test_scaffold.py::test_a_plan_is_refused`.

### R49 — What a change review may hold back · ADDED (D-CHANGE-MAJOR, ADR 0001 D13) · A17.5

- **R49.1 — Rounds since the full review.** GIVEN runs of a unit with a `full` run among them · WHEN a round is counted, for the note of `review`, for the stop of
  R6.23 or for the stamp · THEN only the runs since the later of the last stamp and the last `full` run count, that `full` run included; a run of a worker-level reviewer starts nothing anew; the note
  also names the number of all runs since the stamp. Test: `unit tests/review/test_driver.py::test_a_full_review_starts_the_rounds_anew`.
- **R49.2 — A quote.** GIVEN a change review whose answer has a `major` or `blocking` finding without `quote`, or with a `quote` that is neither in the reviewed text nor in the plan · WHEN it
  is read · THEN the reviewer is asked once more to quote the statement, for an omission the one that misleads without it, or to make the finding minor; when that answer
  does not fit or the engine fails, the first one stands, and the report says that the finding quotes nothing. Test:
  `unit tests/review/test_driver.py::test_a_major_finding_of_a_change_review_quotes`.
- **R49.3 — The rule named.** GIVEN a finding with `rule` · WHEN the report is written · THEN it shows the rule; `result.toml` keeps it. Test:
  `unit tests/review/test_rules.py::test_a_finding_names_its_rule`.

### R50 — One page says what a good article holds · ADDED (D-METHOD-CONTENT, ADR 0005 D11) · A17.5

- **R50.1 — For the reviewer.** GIVEN a review in any mode · WHEN the prompt is built · THEN it holds `method/content.md` after `method/review.md`, and the
  `checklist` of the run record covers both. Test: `unit tests/review/test_driver.py::test_the_reviewer_gets_the_page_on_content`.

### R51 — A claim written out, a number that waits for its code · ADDED (D-CLAIM-STATEMENT, ADR 0002 D11) · A17.5

- **R51.1 — One note.** GIVEN a plan with claims that have no `statement` · WHEN `check` runs · THEN one note names them all and the exit code does not change. Test:
  `unit tests/checks/test_articles.py::test_claims_without_a_statement_are_one_note`.
- **R51.2 — A changed claim.** GIVEN a claim whose `statement` was added or changed after the base run · WHEN a change review is prepared · THEN the claim counts as changed. Test:
  `unit tests/review/test_pack.py::test_an_added_claim_statement_is_a_changed_claim`.
- **R51.3 — No value yet.** GIVEN a row of `expect` without `value` · WHEN `check` runs · THEN it is an error naming the run and the label, and the rest of the plan is checked; with `--run`
  the printed number is named. Test: `unit tests/checks/test_articles.py::test_a_value_not_filled_in_yet_is_an_error_and_the_plan_is_still_checked`,
  `unit tests/checks/test_executions.py::test_a_value_not_filled_in_yet_is_named_with_what_was_printed`.
- **R51.4 — No review, no stamp.** GIVEN such a row · WHEN `review` or `stamp` runs · THEN it is refused, `review` before any engine is called. Test:
  `unit tests/review/test_driver.py::test_a_value_not_filled_in_yet_stops_the_review`,
  `unit tests/review/test_stamp.py::test_a_value_not_filled_in_yet_cannot_stamp`.

### R52 — Copies of code, mirrors and thin copies · ADDED (D-SRC-GIT, ADR 0002 D12) · A17.21

- **R52.1 — One file of a repository.** GIVEN a `git:` key and a file · WHEN `sources add` runs with `--partial` naming its path · THEN it is registered and served like any other copy, and
  a review gives it unchanged; without `--partial` it is refused. Test: `unit tests/sources/test_sources.py::test_add_a_git_file_at_its_commit`,
  `unit tests/sources/test_sources.py::test_a_git_copy_is_served_like_any_other`,
  `unit tests/review/test_driver.py::test_review_gives_the_copy_of_a_git_file_as_it_is`.
- **R52.2 — A mirror.** GIVEN `--mirror URL` · WHEN `sources add` runs · THEN the row has `origin = mirror`, that address in `source` and the source's own in `url`; a mirror on the
  source's own host is refused. Test: `unit tests/sources/test_sources.py::test_add_a_mirror_keeps_the_address_of_the_source`,
  `unit tests/sources/test_sources.py::test_add_refuses_a_mirror_that_is_none`.
- **R52.3 — Little text.** GIVEN a whole text copy with under 1500 words of readable text · WHEN `sources add` runs · THEN the row is written and a note gives the number of words; a PDF, a
  fragment and a `git:` file get none. Test: `unit tests/sources/test_sources.py::test_add_notes_a_thin_text_copy`,
  `unit tests/sources/test_sources.py::test_add_says_nothing_of_other_copies`.
- **R52.4 — A PDF without text.** GIVEN `sources.pdf_text` and a PDF it reads no text from · WHEN `sources add` runs · THEN the row is written and a note names the reason; without the command
  nothing is said. Test: `unit tests/sources/test_sources.py::test_add_notes_a_pdf_that_gives_no_text`.

### R53 — The topics of a plan are checked · ADDED (D-PLAN-TOPICS, ADR 0002 D13) · A17.5

- **R53.1 — A topic that nothing carries.** GIVEN `[[plan.topic]]` rows · WHEN `check` runs · THEN a `required` topic without a claim, a claim id the plan lacks, `elsewhere` without
  `unit` and `left-out` without `why` are errors naming the topic; `brief` needs no claim. Test: `unit tests/checks/test_articles.py::test_topic_defect_fails`,
  `unit tests/checks/test_articles.py::test_topic_that_needs_no_claim_is_silent`.
- **R53.2 — Notes.** GIVEN a topic whose `unit` does not exist, or claims that no topic names · WHEN `check` runs · THEN each such unit is a note, the claims are one note, and the exit code
  does not change. Test: `unit tests/checks/test_articles.py::test_topic_unit_that_does_not_exist_is_a_note`,
  `unit tests/checks/test_articles.py::test_claims_no_topic_names_are_one_note`.
- **R53.3 — Earlier plans.** GIVEN a plan with `theses` and no topic · WHEN `check` runs · THEN nothing is said about topics. Test:
  `unit tests/checks/test_articles.py::test_plan_with_only_theses_gives_no_topic_finding`.
- **R53.4 — The template.** GIVEN `azvedi new` · WHEN the plan is written · THEN it holds a commented topic block with the allowed values of `treat`. Test:
  `unit tests/test_scaffold.py::test_plan_template_topic_block_is_valid_once_uncommented`.

### R54 — A kind of work goes to the executor the user registered · ADDED (D-WORK-ROUTES, D-WORK-KINDS, ADR 0006 D06, D07) · A17.22

- **R54.1 — Who does what.** GIVEN `[work]` and `[own.<harness>]` in `study.toml` · WHEN `azvedi work` runs without a kind · THEN it prints each kind with its level and executors, for an engine whether
  it may be used and until when it counts as down; the machine's `work.toml` replaces what it names and may hold neither `external` nor `never`. Test:
  `unit tests/test_work_command.py::test_the_listing_names_level_executors_use_and_the_time_until_down`,
  `unit tests/test_work_command.py::test_the_machine_replaces_each_key_it_names_and_own_by_harness`,
  `unit tests/test_work_command.py::test_the_machine_file_may_not_hold_what_the_project_decides`.
- **R54.2 — Which engine may.** GIVEN an engine for a kind outside `external`, of too low a level, or without a model · WHEN the kind runs · THEN the engine is passed over with the reason; with no
  executor left the command names every reason and exits 2. Test:
  `unit tests/test_work_command.py::test_a_level_too_low_skips_the_engine_and_own_ends_the_search`,
  `unit tests/test_work_command.py::test_an_engine_without_a_model_may_not_be_used`,
  `unit tests/test_work_command.py::test_no_executor_left_names_each_reason_and_the_level`.
- **R54.3 — Own.** GIVEN `own` is reached, or the kind is `write` or `edit` · WHEN the command runs · THEN nothing is started: it names the agent of the harness for the level, the instructions and the
  material. Test: `unit tests/test_work_command.py::test_own_prints_the_agent_the_instructions_and_the_material`,
  `unit tests/test_work_command.py::test_writing_kinds_always_end_at_own_and_only_echo_the_material`.
- **R54.4 — Only what was named.** GIVEN `--file` and `--source` · WHEN an engine works · THEN its folder holds those files and copies only; a file outside the project or covered by `never` is refused
  before any call. Test: `unit tests/test_work_command.py::test_an_engine_works_in_a_folder_of_the_given_files_only`,
  `unit tests/test_work_command.py::test_what_is_refused_before_any_call`.
- **R54.5 — Own list first.** GIVEN `gap-check` · WHEN an engine runs it · THEN it gets the plan only after it has written its own list. Test:
  `unit tests/test_work_command.py::test_gap_check_gives_the_second_files_only_in_the_second_step`.
- **R54.6 — Quotations.** GIVEN the answer of `source-search` · WHEN it is read · THEN each quotation is compared with the copy, one that is not there is marked, listed first and the exit code is 1; a wrong
  form is asked for once more. Test: `unit tests/test_work_command.py::test_a_quote_that_is_not_in_the_copy_is_marked_listed_first_and_exits_1`,
  `unit tests/test_work_command.py::test_a_wrong_block_is_asked_for_once_more_in_the_same_session`.
- **R54.7 — Failures.** GIVEN an engine out of reach · WHEN the kind runs · THEN it is remembered as in R46.4 and the next executor works; another failure stops the command and keeps the scratch folder.
  `.azvedi/work.jsonl` keeps engine, model, tokens and replacements. Test:
  `unit tests/test_work_command.py::test_an_engine_out_of_reach_is_remembered_and_the_next_one_works`,
  `unit tests/test_work_command.py::test_any_other_failure_stops_keeps_the_folder_and_tries_no_other`.
- **R54.8 — Phrases need a strong model.** GIVEN `phrase-check` · WHEN the command picks who does it · THEN it takes a verifier-level engine or the `strong` agent of the harness, never a
  worker-level one (D-PHRASE-LEVEL, ADR 0001 D17). Test: `unit tests/test_work_command.py::test_the_check_of_general_phrases_needs_a_strong_model`.

### R55 — A long article is a reason to look at the section · ADDED (D-SECTION-REVIEW, ADR 0007 D08) · A17.6

- **R55.1 — One note.** GIVEN `[check].max_words` and a unit whose article has more words · WHEN `check` runs · THEN one note gives both numbers and the exit code does not change; without the key nothing is
  said. Test: `unit tests/checks/test_length.py::test_an_article_over_the_limit_gets_one_note`,
  `unit tests/checks/test_length.py::test_there_is_no_limit_by_default_and_only_units_are_measured`.

### R56 — A read-only reader for any project · ADDED (D-READER-PORT, ADR 0004 D07) · A17.13

`azvedi reader` SHALL serve the project's units, their articles, code and charts to a browser, from the contract alone. It SHALL write nothing, SHALL need no network, and SHALL serve no file outside
the project or below a hidden name.

- **R56.1 — Any project.** GIVEN two projects with different `[[units]]` and folder names · WHEN the tree is asked for · THEN it holds exactly the units discovery finds, by parent, with the
  article's heading as the title, in the order of discovery. Test:
  `unit tests/reader/test_tree.py::test_the_tree_is_the_units_discovery_finds_by_parent`,
  `unit tests/reader/test_tree.py::test_the_order_is_that_of_discovery`,
  `unit tests/reader/test_app.py::test_the_tree`.
- **R56.12 — A folder without a unit.** GIVEN units with no unit above them that lie in one top folder of the project · WHEN the tree is asked for · THEN they hang below one entry for that folder, in
  the place of its first unit; the entry is titled by the heading of the folder's `README.md` and opens it, or by the folder's name, opening nothing. A unit directly in the root folder stays at the top. Test:
  `unit tests/reader/test_tree.py::test_units_with_no_unit_above_them_hang_below_one_entry_of_their_top_folder`,
  `unit tests/reader/test_tree.py::test_a_unit_in_a_top_folder_needs_no_folder_entry`,
  `unit tests/reader/test_tree.py::test_a_folder_page_goes_through_the_guard`,
  `unit tests/reader/test_app.py::test_the_crumbs_begin_with_the_folder_and_its_page_lists_its_units`.
- **R56.2 — An article.** GIVEN an article with a table, code, a formula, a `mermaid` block and links to another unit, a heading, a picture and a chart · WHEN shown · THEN each is rendered and each
  link leads to its place in the reader. Test:
  `unit tests/reader/test_app.py::test_an_article_is_rendered_and_its_links_lead_into_the_reader`,
  `unit tests/reader/test_app.py::test_anchors_follow_the_rule_of_check`,
  `unit tests/reader/test_tree.py::test_links_lead_to_their_places_in_the_reader`.
- **R56.3 — The solution is apart.** GIVEN a unit with files that match the contract's `answers` · WHEN the article is asked for · THEN they are named as answers, apart from the other companions, and
  their text is not in the reply. Test:
  `unit tests/reader/test_app.py::test_the_solution_is_named_apart_and_not_quoted`,
  `unit tests/reader/test_tree.py::test_answers_are_apart_by_the_patterns_of_the_contract`.
- **R56.4 — What may be read.** GIVEN `..`, an absolute path, a hidden folder or file, a symbolic link that leaves the project or leads to a hidden file, and a file type outside the
  list · WHEN asked for · THEN each is refused with 404 and nothing of the file, its real path included, is in the reply. Test:
  `unit tests/reader/test_files.py::test_refused`,
  `unit tests/reader/test_files.py::test_a_loop_of_links_is_refused`,
  `unit tests/reader/test_app.py::test_every_refusal_reads_the_same`,
  `unit tests/reader/test_tree.py::test_a_unit_whose_article_leaves_the_project_is_not_read`.
- **R56.5 — A chart is no part of the reader.** GIVEN an HTML chart · WHEN served, inside an article or on its own · THEN the reply isolates it from the reader's origin by a `sandbox` policy without
  `allow-same-origin`, and its scripts still run. Test:
  `unit tests/reader/test_app.py::test_a_chart_is_isolated_in_a_frame_and_on_its_own`.
- **R56.6 — A page runs only the reader's scripts.** GIVEN an article with a `<script>` tag, an `onclick` attribute and a `javascript:` link · WHEN shown · THEN none of them runs: the page's policy
  allows scripts from the reader's files alone. Test:
  `unit tests/reader/test_app.py::test_a_page_runs_only_the_readers_scripts`,
  `unit tests/reader/test_app.py::test_source_is_never_served_as_a_script_or_a_page`.
- **R56.7 — Local by default.** GIVEN no options · WHEN started · THEN it listens on the loopback address only, and a request whose `Host` is neither a loopback name nor one given
  with `--allow-host` is refused. Test:
  `unit tests/reader/test_command.py::test_it_listens_on_the_loopback_address_by_default`,
  `unit tests/reader/test_app.py::test_loopback_names_are_answered`,
  `unit tests/reader/test_app.py::test_a_foreign_host_is_refused`,
  `unit tests/reader/test_app.py::test_an_allowed_host_is_answered`.
- **R56.8 — No network.** GIVEN a chart that loads Plotly from its public address in the shipped version · WHEN served · THEN the address is the reader's own file; another version keeps its address. Test:
  `unit tests/reader/test_files.py::test_a_shipped_plotly_is_the_readers_own_file`,
  `unit tests/reader/test_app.py::test_the_network_is_not_needed_for_a_shipped_plotly`.
- **R56.9 — Without the extra.** GIVEN no `reader` extra · WHEN `azvedi reader` runs · THEN it exits 2 and names the install command; every other command works. Test:
  `unit tests/reader/test_command.py::test_without_the_extra_the_command_exits_2_and_names_the_install_command`.
- **R56.10 — Language.** GIVEN `[language].texts` `en` or `ru` · WHEN the page is shown · THEN its own words come from that catalogue; both catalogues have the same keys. Test:
  `unit tests/reader/test_app.py::test_the_pages_own_words_come_from_the_catalogue`,
  `unit tests/reader/test_command.py::test_both_catalogues_have_the_same_words`,
  `unit tests/reader/test_app.py::test_the_page_holds_no_words_of_its_own_and_asks_for_those_it_shows`.
- **R56.11 — Read only.** GIVEN a running reader · WHEN every address is used · THEN no file of the project changes, and a method other than GET and HEAD is refused. Test:
  `unit tests/reader/test_app.py::test_every_address_leaves_the_project_as_it_was`.

| Athlos | Requirements |
|---|---|
| A17.1 reference baseline and golden fixtures | R21.1 |
| A17.2 contract, markers, discovery, work levels, machine-record schemas (first deliverable, owner-accepted) | R1, R2, R3, R22.1, R22.2 |
| A17.3 digest, status, stamp, restamp, stamp gate | R4, R6.1, R6.2, R5.1–R5.10, R6.4–R6.12, R6.15–R6.17, R7.1–R7.5 |
| A17.4 sources, manifest, claim inventory, quote cards, evidence gate, freshness | R8, R9, R10, R23.1–R23.4, R23.6–R23.10, R27.1, R29, R32.1–R32.5, R42 |
| A17.5 review driver, run records, `full` and `pre-check` modes, engine adapter, E5 sandbox, spend block, skeleton pack | R11, R12, R22.3, R23.5, R23.11, R23.12, R24.1–R24.3, R24.5, R24.6, R24.11, R24.12, R25.4, R25.6, R26.6, R30, R31, R33, R41, R6.3, R6.13, R6.18–R6.22, R24.4, R24.9, R24.10, R24.13–R24.15, R45, R47, R48, R49, R50, R51, R53 |
| A17.6 mechanical checks | R5.11, R13, R55 |
| A17.7 reference adoption through shims and first stamps | R21.2–R21.5 |
| A17.8 graph, study, author and revision plans | R14, R15, R16, R21.6, R28.1–R28.3, R32.6 |
| A17.9 by-date plans and learner readiness | R17 |
| A17.10 attachment and wrappers | R19 |
| A17.11 similarity port, decision adapter, similarity-assisted coverage mapping | R18, R27.11 |
| A17.12 measurement adapters | R20 |
| A17.13 reader extra | data for a reader: R39; the read-only reader: R56; states, progress, plans and offline use: a spec delta before each step |
| A17.14 charts extra | spec delta before start |
| A17.15 version pin with a synthetic consumer | R19.3 (rerun on the pinned wheel) |
| A17.16 shim removal in the reference | R21.2 retired |
| A17.17 outline packs and two-pass merge, basis-mapping coverage and outline acceptance | R26.1–R26.5, R27.2–R27.10, R27.12–R27.14, R28.5–R28.10 |
| A17.18 change, evidence, editorial and upgrade modes, snapshots and impact set, budgets with reservation and escalation | R6.14, R7.6, R24.7, R24.8, R25.1–R25.3, R25.5, R25.7–R25.9 |
| A17.20 local library: catalogue, places, update, duplicates, folder hints, full text, `lib:` keys | R34, R37 |
| A17.21 sources gathered with the learner | R38, R43, R44, R52 |
| A17.22 delegation: method text and the hook; `[work]` | R40, R46, R54 |

Split requirements keep their header on the earlier step and tag each scenario: R6 and R7 (A17.3 gate and restamps;
A17.18 change-mode and editorial-batch scenarios), R24 and R25 (A17.5 `full`/`pre-check` packs and recorded spend;
A17.18 refinement modes, budgets and escalation), R26 (A17.5 skeleton pack; A17.17 outline packs).
