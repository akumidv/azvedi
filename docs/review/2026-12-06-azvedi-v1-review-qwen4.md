# azvedi v1 — independent review (qwen4)

> **Archived point-in-time review.** Dispositioned in [the design](../design/azvedi.md) and ADRs [0001](../adr/0001-trust-loop.md)–[0008](../adr/0008-identity-and-language.md); the one finding not accepted (hashing raw bytes only) is recorded in the design's § Decisions taken.

> Reviewed: docs/design/azvedi.md, docs/specs/azvedi.spec.md, docs/adr/0001–0007, AGENTS.md, README.md
> at commit `ba0b2d6` plus the working tree. Background consulted: docs/design/initial-design.md (the adopted
> rubric and boundary rules), _aitna/TASKS.md, .github/workflows/akmon.yml, docs/review/2026-12-06-project-review.md.
> The reference project is judged only from what these documents state about it.

## Verdict

The design is coherent and buildable as v1: the trust loop, evidence ladder, token economy and scope machinery hang
together, the ADRs match the design on every accepted code but one (`update` vs contract migration), and the spec's
athlos tags match its closing table row by row. Two stamp-gate preconditions are not implementable as written — the
unit's outcome-required claim inventory has no machine-readable home, and a change review records no covered spans —
so implementation would improvise the semantics of the core gate. The next risks are evidence staleness (time-sensitive
claims are scoped "as of" only offline; the covered-file set and "excluded metadata" are undefined) and economy leaks
(unverified worker briefs feeding scope, cross-language coverage mapping collapsing to verifier judgement, R24.5
blocking the documented independence upgrade, and a full independent pass per editorial typo). README/AGENTS/backlog
drift is cheap to fix but must land before the spec is accepted. With the two blockers and the majors addressed, the
staged parity migration and the M0 pilot are a sound first use.

## Findings

| # | Severity | Area | Location | Finding | Why it matters | Proposed fix |
|---|---|---|---|---|---|---|
| 1 | blocker | trust loop / spec | docs/design/azvedi.md:455, :152-153, :179-181; docs/specs/azvedi.spec.md:154-158 (R10), :477-479 (R28.4) | The skeleton's planned key claims live in prose `brief.md` with no fixed schema (the outline has one: `outline.toml`, R26.3). Nothing defines how the tool learns which claims exist, which are *outcome-required*, and how an article citation binds to a planned claim. | The evidence gate (R10), the uncarded-claim list in packs, and the dropped-claim check (R28.4) all need that inventory. Without it the stamp gate is reviewer-attested, not tool-checked — the core value fails open, and A17.4/A17.6 cannot start. | Give the skeleton a machine-readable block (TOML front-matter in `brief.md` or a sidecar `skeleton.toml`): claim id, kind, outcome-required flag, planned evidence kind. Bind article citations to claim ids through an ASCII marker; `check` parses both; R10/R28.4 gate on the parsed inventory. |
| 2 | blocker | trust loop / token economy | docs/design/azvedi.md:184-188, :152-155, :397; docs/specs/azvedi.spec.md:103-104 (R6.3) | R6.3 refuses an edit outside the reviewed diff, but the report schema records no covered hunks/spans, "affected sections" has no definition or owner, and the previous accepted report's "summary" has no named producer. | The scoped-change-review economy (ADR 0006 D04) rests on this gate. As written the tool cannot check diff coverage, and an author-chosen "affected" scope or a worker-softened summary hides impact. | Add `covered_hunks` (or reviewed spans) and the shipped diff digest to the change-review report; the pack records the file set and diff it shipped. Define affected sections tool-side: sections containing diff hunks + sections citing changed evidence ids + outcome and self-check sections always. Extract the previous report's summary tool-side (verbatim findings + dispositions). |
| 3 | major | coherence / token economy | docs/specs/azvedi.spec.md:405-406 (R24.5); docs/design/azvedi.md:175-176, :190-191 | "Never build a review pack for a unit whose digest is already stamped" contradicts §7: `status --independence` exists so a cross-family review can follow a `same-family-clean` stamp of the same content, and the M0 pilot compares both kinds on the same units. | The documented independence-upgrade path and the pilot's yield comparison are blocked by the spec's own pack rule. | Refuse re-review only at the same independence level with no new signal; allow an explicit upgrade/second-pass mode for a stamped digest (`pack review --upgrade-independence`), default refusal unchanged. |
| 4 | major | coherence | docs/specs/azvedi.spec.md:92-110 (R6, R6.4); docs/design/azvedi.md:150-151, :174; docs/adr/0007-scope-and-review-independence.md:47-49 | R6's stamp-record field list omits `independence`, which design §6/§7 and ADR 0007 D02 require; R6.4 tests "every listed field". `status --independence` has no specified source. | The stamp is the trust artifact; a field the design and ADR commit to is untested and unspecified, and the upgrade listing (finding 3) cannot be built. | Add `independence` (and the author engine/family, finding 10) to R6 and R6.4; add a `status --independence` scenario. |
| 5 | major | coherence | docs/adr/0005-packaging-attachment.md:70-71 (D04); docs/design/azvedi.md:114-115; docs/specs/azvedi.spec.md:24-26 (R1.4) | ADR 0005 D04: `update` "rewrites the record and never the contract (contract migrations are separate)". Design §5 and R1.4: `azvedi update` applies registered contract migrations. | An accepted ADR contradicts the design and a SHALL on the same verb; implementers cannot tell what `update` owns. | Reconcile explicitly: `update` refreshes the record and *proposes* contract migrations as a separate owner-accepted output (R1.4 already withholds overwrite), or name a distinct verb; amend D04's wording and the README verb list (finding 12). |
| 6 | major | trust loop / evidence | docs/design/azvedi.md:235-239, :582; docs/adr/0002-evidence.md:21; _aitna/TASKS.md:27 (A14) | "No claim is time-sensitive unless scoped as of `retrieved`" is an **offline-gate** condition only. An online review can stamp an unscoped time-sensitive claim; nothing re-fetches or expires cached evidence, and the bound id (`key@retrieved#sha8`) never changes, so no derived state fires when the live source changes. The design's disposition claims A14 answered, but A14's cache-refresh cadence appears nowhere. | `verified` survives a substantive change of the live evidence — the status lies by omission. A backlog item is marked answered while its core ask was dropped in consolidation. | Require as-of scoping for time-sensitive claim kinds regardless of network mode, or declare a refresh cadence in the contract with a derived `evidence-stale` state; reopen the A14 disposition or record the cadence decision. |
| 7 | major | trust loop | docs/design/azvedi.md:130-133, :142-145, :156-159; docs/specs/azvedi.spec.md:59-63 (R4), :119-121 (R7.3) | Which files are "covered" is decided by prose ("companions that serve the same outcome"); a new companion added outside that judgement call evades the digest entirely. "Excluded metadata" has no enumeration. | A substantive addition can leave the digest unchanged, and an unbounded exclusion is an editorial loophole — both defeat the fingerprint ratchet. | Define coverage mechanically: all files under the unit root matching contract patterns, new files automatically included, exclusions declared and checked. Define excluded metadata as an enumerated set of tool-written fields, never free prose. Add scenarios: new companion → `changed-after-review`; prose in an excluded region → not editorial. |
| 8 | major | token economy / scope | docs/design/azvedi.md:369, :382-386, :462; docs/adr/0006-token-economy.md:42-45 (D02) | Rule 2 and D02 say the tool verifies *each* worker output, but the verification list covers quotes, keys and hunks — not briefs. A condensation can drop or distort conditions silently, and the worker-made corpus brief feeds the outline/skeleton passes. | A distorted corpus brief narrows scope invisibly — the exact failure §17 exists to prevent — and "workers return only tool-verifiable facts" is overclaimed for the one output that shapes coverage. | Split brief kinds: assemble the coverage corpus brief tool-side from declared unit outcomes + ids + digests (no model); keep authoring briefs worker-made but carry per-item unit id + digest so the tool checks referential integrity, with verifier spot-checks for scope-critical content. Amend D02 to name what is checked per kind. |
| 9 | major | scope / token economy | docs/design/azvedi.md:489-495, :454, :484-486; docs/specs/azvedi.spec.md:456-457 (R27.2) | TOC-card entries are verbatim in the source's language; outline surface text is in the learner's language. The stdlib BM25 default finds no cross-language matches, so for any non-English consumer every mapping is "uncertain" and falls to the verifier. | The "tool coverage check" becomes model judgement at verifier cost, and R27.2's deterministic gap test does not reflect real behaviour; coverage — the highest-leverage step — degrades exactly where the method is sold as language-neutral. | Make the primary mapping mechanical through the item's `basis: source:<key>#<locator>`: an entry is covered when an item cites its source + locator. Use similarity only for entries no item cites, with worker-proposed anchored mappings and verifier confirmation of the uncertain remainder. |
| 10 | major | review independence | docs/design/azvedi.md:168-176, :182-183; docs/specs/azvedi.spec.md:205-210 (R12.6/R12.7); docs/adr/0007-scope-and-review-independence.md (D02) | Cleanliness rests on a driver-controlled fresh process/pack plus detecting forbidden reads in the engine log. Log formats are harness-specific; no adapter contract or fail-closed rule exists for a harness that does not log reads. Independence is computed against the author family in the *current* contract, and neither report nor stamp records the author engine/family actually used. The disposable worktree also carries the consumer's auto-loaded instruction files into the reviewer context unscrubbed. | `same-family-clean` is a full stamp; if isolation cannot be established or the author family drifts after authoring, the recorded independence is unverifiable and the fallback silently weakens. | Record in report/stamp: author engine + family at review time, and isolation evidence (copy id, scrubbed environment, log adapter + parse outcome). Refuse `same-family-clean` when isolation cannot be established (fail closed). Strip or whitelist auto-loaded instruction files in the review copy; define the log-adapter interface in §7. |
| 11 | major | trust loop | docs/design/azvedi.md:186-188, :152-153; docs/specs/azvedi.spec.md:100-102 (R6.2) | The gate refuses a major finding with *no* disposition, but any disposition string passes; the allowed values and the writer (reviewer? orchestrator? author?) are undefined. | An author-written "disagree, ignore" satisfies the gate; triage becomes a rubber stamp the tool cannot distinguish from a real resolution. | Define an enum (e.g. `fixed-in-reviewed-diff` / `rejected-with-reason` / `open`) and the writer (reviewer or orchestrator-verifier, never the author); `open` on an outcome-required claim refuses; "fixed" requires the fix inside the reviewed digest, else a change review; record the disposition's author. |
| 12 | minor | coherence | README.md:85,230 (goal enum), :69,215 (plan verbs), :67,213 (`ingest`/`migrate`), :113,258 (skill `draft`), :37 (study plan "cut by your hours"), :94,239 (`unit_root`); docs/design/azvedi.md:117-119, :330-338, :289-295; docs/specs/azvedi.spec.md:19-21 (R1.3) | README (both languages) disagrees with the accepted design: goals `learn\|revise\|interview` vs `learn\|exam\|interview\|field-entry`; plan kinds `revise`/`interview` vs `revision`/`by-date`; verbs `ingest`/`migrate` absent from §14 while `update`, `cards`, `pack`, `coverage`, `graph`, `metrics` are missing; skill `draft` vs `capture` and no `scope`; the hours cut belongs to by-date, not study; the minimal contract shows a `unit_root` string vs declared glob patterns. | The entry point advertises an interface the spec will not implement; first consumers copy the README example into a contract that fails R1.3. | Regenerate the README interface sections from §5/§14/§17 in both languages; move the budget claim to by-date; show the declared-pattern layout. |
| 13 | minor | coherence | AGENTS.md:46-47; docs/design/azvedi.md:454-455 | AGENTS.md: LLM inputs "(a skeleton, prerequisites, weights — reviewed by a human)". §17: the skeleton is accepted by the **orchestrator** (a model); only the outline goes to the owner, and that code is still open. | The always-on entry point overstates human control of scope inputs; a reader of AGENTS.md believes skeletons are human-reviewed when the design says otherwise. | Align AGENTS.md with the §17 acceptance table, or decide that skeletons also need human acknowledgement; keep the plans-by-code sentence intact. |
| 14 | minor | spec quality | docs/specs/azvedi.spec.md:76-78 vs :89-90 (R5/R5.4), :303-304 (R18.3) vs docs/design/azvedi.md:255-257, :465 (R28) vs :4-7 and docs/design/azvedi.md:574-576 | Three wording defects: R5 forbids writing *any* derived state into a file while R5.4 writes generated progress tables; R18.3 allows a model-proposed edge to be "absent or flagged" while §9 flags it in every plan that uses it (absence silently drops a prerequisite); R28 cites open D-OUTLINE-ACCEPT (a) as a ground, which the spec's own notation reserves for accepted codes. | Each is a small contradiction an implementer can resolve the wrong way: derived states in status lines, silently dropped prerequisites, or a spec that pre-decides an open owner decision. | R5: forbid derived states in status lines, exempt generated tables. R18.3: require present-and-flagged. R28: mark conditional on D-OUTLINE-ACCEPT (and note the D-OUTLINE-DUAL default for R27.5), or resolve the codes before accepting the spec, as the design's Resume point already orders. |
| 15 | minor | spec quality | docs/specs/azvedi.spec.md:240-241 (R14.3), :221-223 (R13.2), :51-52 (R3.2) | Test classes mislabeled: R14.3 asserts `git status` unchanged (needs a git fixture — conf, not unit); R13.2 runs commands in a core-only environment (conf; the import-graph scan is the unit part); R3.2 lists units via the **reader**, an extra, inside a unit test. | Planned test paths that cannot exist as written undermine the athlos plan's test discipline and the stdlib-core CI story. | Reclassify R14.3 and R13.2's command-run as `conf` (keep a unit import-scan); in R3.2 replace reader with `plan`, or move reader discovery to a conf/extras test. |
| 16 | minor | trust loop / checks | docs/design/azvedi.md:72 (checks/ list), :146-149; README.md:124; docs/specs/azvedi.spec.md:76-90 (R5) | Nothing checks the *written* status line against the derived state: a hand-typed `verified` word in an article is caught by no check (the checks/ list has no status check, though README promises one), and R5 has no scenario for a typed verified word without a stamp. | `status` derives correctly, but the article itself can lie to a human browsing the repository — and the README advertises a check that the design does not contain. | Add a check: the written status line must match the derived state (or only `draft` is hand-writable). Add an R5 scenario: typed verified without a stamp → status reports draft and check fails. |
| 17 | minor | evidence | docs/design/azvedi.md:415 ("near the locator"), :235-239, :219; docs/specs/azvedi.spec.md:376 (R23), :172-183 (R11) | "Near the locator" has no bound — a quote found anywhere in the copy could pass with a wrong locator, re-enabling cross-section cherry-picking. The offline gate's sha256 re-verification is phrased as a review-time fact but no tool step owns it, and on a machine without the corpus it is unclear whether stamp re-verifies files or trusts a record. | Card safety against dropped conditions rests on the quote being *at* the cited place; offline acceptance rests on re-verification being a recorded tool act, not a reviewer claim. | Define locator verification as anchor + bounded window (contract, default ±N lines or the named section). Make re-verification a driver tool step (`sources verify` at pack time) recorded in the pack/report; the stamp gate checks that record; R2-backed claims cannot count as opened where the corpus is absent. |
| 18 | minor | scope | docs/design/azvedi.md:499 ("merges the passes by id"), :455 (skeleton binds outline digest); docs/specs/azvedi.spec.md:461-462 (R27.5) | Two independent outline passes mint different ASCII ids, so merging "by id" cannot work; the merge key is undefined. A skeleton records the outline digest it was cut from, but no check flags a skeleton cut from a superseded outline, and re-acceptance after an outline edit is undefined. | Disagreement reporting and downstream gap nodes need stable item identity; without a drift signal the accepted scope silently diverges from the units built against it. Shared blind spots (both passes drawing on the same coverage sources and memory canon) remain the residual risk the `basis`/`unsure`/`out-of-scope` lists only partially offset. | Define the merge key (normalised surface text + similarity threshold, ids assigned after merge); add an informational check when a skeleton's outline digest differs from the current accepted outline; require re-acceptance after a substantive outline edit. |
| 19 | minor | process / feasibility | _aitna/TASKS.md:11-30 vs docs/design/azvedi.md:580-583; .github/workflows/akmon.yml:1-11; docs/review/2026-12-06-project-review.md (F1/F2) | The backlog still lists A2–A16 as `active` although the design dispositions them as answered/deferred, and A17's line names ADR 0001–0006 with D-CARDS open (D-CARDS is accepted in 0002 D03; 0007 exists; the open codes are D-OUTLINE-*). CI runs only `akmon sync --check` and `verify` — no tests, no lint — although the spec's every requirement names a test path and the pre-commit pipeline makes tests mandatory. F1/F2 of the 2026-12-06 project review flagged this and remain open. | The first athlos steps (A17.2 onward) produce tests nothing runs; the backlog misstates what is decided, which is how open codes get referenced as settled (the failure design §2 records). | Move answered A2–A16 to done/deferred per the disposition; refresh A17 (ADR 0001–0007, open D-OUTLINE-*); add a pytest + ruff job (and pin the runner, C1) before A17.2 starts. |
| 20 | minor | token economy | docs/design/azvedi.md:156-159; docs/adr/0001-trust-loop.md (D02) | Every editorial restamp needs an independent confirming report; across a 257-unit migration each typo-level fix pays a verifier pass, and no batching path is defined. | D02's own reconsider clause anticipates editorial confirmation becoming a dominant cost; the migration is exactly where it will. | Allow one confirming report to cover a declared set of editorial diffs, each bound to its base→new digest pair, still independent; measure the yield in M0. |
| 21 | minor | v1 scope | docs/design/azvedi.md:276-280; docs/specs/azvedi.spec.md:299-307 (R18.2/R18.4); docs/adr/0003-graph-similarity-plans.md (D03) | The process/library adapter and the `outcome` feedback loop target an external decision module that exists only as a design (`metis`); v1 needs the port + lexical default (coverage uses it), not the adapter plumbing. | Building and testing adapter + feedback machinery against a nonexistent counterpart is speculative surface for a first version with zero stamped units. | Keep R18.1/R18.3 and the message schema documented; defer R18.2/R18.4 to a post-pilot spec delta (or keep them as fake-adapter contract tests only), and say so in D03's consequences. |
| 22 | minor | language neutrality | docs/specs/azvedi.spec.md:224-225 (R13.3); docs/design/azvedi.md:108 (§4 casefold/NFC), :112-116 (§5 contract list) | R13.3 anchors must match "the configured renderer's slug rule", but §5's contract contents declare no renderer/slug field, and §4's universal `str.casefold` is not a renderer slug algorithm (e.g. `ß`→`ss`, dotted capitals) — using it for anchors leaks a locale-independent assumption into non-ASCII heading matching. | The one place a natural-language surface still meets parsing is anchor computation; without a declared slug rule, Unicode headings pass or fail depending on an unspecified algorithm. | Declare the slug algorithm per renderer in the contract and add it to §5's list; limit §4's casefold claim to ids/labels, not anchors. |
| 23 | question | trust loop | docs/design/azvedi.md:142-145, :123-125, :156-159, :182; docs/specs/azvedi.spec.md:115-117 (R7.2), :187-193 (R12) | (a) Are digest paths unit-relative or project-relative? It determines whether a unit rename/alias move trips the digest and how the rename rule and alias map interact. (b) A "disposable worktree" checks out a commit, but the current digest is over working-tree files: how is the read-only copy materialised so its digest equals the current one when edits are uncommitted? | Both are fail-safe today (the gate refuses mismatches) but undefined workflows: the owner cannot tell whether a rename needs a restamp, or whether review requires a commit first. | Pin the path scope (recommend unit-relative paths + alias-stable ids, or project-relative + rename→editorial restamp, explicitly). Build the review copy tool-side from the current covered files, or require a clean tree before review; state which in §7. |
| 24 | question | review / evidence | docs/design/azvedi.md:184 (`shell`), :153-154 (gate), :220 (R3); docs/specs/azvedi.spec.md:168-170 (R10.5) | What does the `shell` header record, and does any gate read it? Is "a computed unit reviewed without execution" about the reviewer's attempt or the tool's E5 rerun, and where is the execution result recorded? | An undefined header field and an ambiguous gate condition cannot be tested; R10.5 tests tolerance but no scenario covers "reviewed without execution". | Define `shell` (engine shell access) and its gate consequence, or drop it from v1. Name the tool rerun as the execution of record, recorded in the report (command, inputs, tolerance, result), and add the refusal scenario. |

## Open decisions

- **D-OUTLINE-ACCEPT** — (a) the owner acknowledges after reading the coverage report — scope is the highest-leverage
  model output; a model accepting its own scope is the failure §17 exists to prevent, and (a) keeps `model-proposed`
  flags honest until a human has seen the report.
- **D-OUTLINE-DUAL** — (a) two passes for a theme outline, one for a unit skeleton — the outline is short, cheap to
  double, and bounds every downstream unit; skeletons are numerous and already constrained by the accepted outline.
- **D-RULES-LANG (ADR 0005 D07 vs the akmon English-artifacts rule)** — keep consumer topic rules in the user's
  language and state in D07's consequences that the English rule governs package/dev working texts only — the two
  rules own different owners' texts; record the boundary explicitly instead of translating rules.

## What is good and must not be lost

- **The tool-only stamp bound to a content digest**, derived states never typed, the `d1` generation marker, and the
  decision to adopt digest v1 *now* while zero stamps exist — free today, impossible later (§2, ADR 0001 D01).
- **`asserted_by` separate from `extracted_by`**; `gap` distinct from *unknown*; the `unreviewed-ordering` flag; hard
  cycles failing only the plans that touch them (§9, ADR 0003 D02).
- **E7 never counts, alone or in any number**; the claim-kind-relative evidence table (descriptive material is
  first-class, no generator demanded of it); corroboration by class allowlist + distinct `line` ids; the online check
  for R4 on `web:` keys (§8, ADR 0002 D02).
- **Offline acceptance by per-claim access** instead of a blanket `network: yes`, and address status as a fact about
  the address, never about an agent's failure (§8, ADR 0002 D01).
- **The token-economy spine**: levels of work, tool-verified worker output, escalation on signal one level at a time,
  budgets that stop, cache-stable deterministic packs, the `access` column, cards that never carry an outcome, and the
  reviewer's right to commission its own cards (§16, ADR 0006).
- **Scope as a separate clean-context verifier task with a package-owned preamble**; memory legitimate for scope and
  never for evidence; `basis` per item; coverage material explicitly not evidence (§17, ADR 0007 D01).
- **Plans by code as pure functions** with a total tie-break chain; `demonstrated` never merged with `verified`;
  unknown effort reported, never guessed (§11).
- **Parity-before-removal migration** with golden fixtures and honestly labeled live tests (`live M1/M2`); the stdlib
  core boundary; extras last (§15, ADR 0004).
- **Spec discipline**: every SHALL carries GIVEN/WHEN/THEN scenarios and an athlos tag, and the tags match the closing
  table row by row (verified); failure-path scenarios exist for nearly every requirement.

## Design note — the graph model (v1 fixes / post-pilot deltas)

> Added at the owner's request after the archived review above; the findings table stays point-in-time. The design
> moved during dispositioning, so this note cites it by section, not line. Sources: ADR 0003; the superseded
> study-graph.md and graph-pipeline.md (research, not current truth). The reference corpus is judged only from what
> those documents state about it.

### Position

The v1 graph is deliberately minimal (§9, ADR 0003 D02): `unit`/`gap` nodes, `requires` edges, in-memory projection.
The landed claim inventory (§8, D-CLAIMS) changes the economics of the post-pilot list: claim ids, kinds,
`outcome_required`, `time_sensitive` and `depends_on` now exist as machine-readable data the gate already parses, so
the first graph delta needs **no new declaration surface** — it is a projection of data that exists. The principle
below: pull forward only pieces that close a named defect; everything else returns as a pilot-gated spec delta. One
graph, three projections — order (plans), coverage paths (scope and review), vocabulary (terms and reader).

### v1 fixes — cheap, no new declaration surface

1. **Citation-first coverage mapping** (finding 9, still open). §17's coverage check maps TOC-card entries to outline
   items through the similarity port only, while every item already carries `basis: source:<key>#<locator>` and every
   skeleton carries its outline item id and outline digest. Make the exact `key#locator` match the primary,
   tool-verifiable coverage edge; similarity stays a fallback proposal for entries no item cites, verifier-confirmed.
   Language-neutral by construction — the cross-language collapse of the BM25 default disappears for the cited chain.
2. **Outline→unit coverage from existing data.** The skeleton's outline item id gives the outline→unit map
   mechanically; no similarity is needed where the citation exists. Report: accepted items with no unit (already `gap`
   nodes), and item depth-per-goal against the unit's inventory kinds. Coverage becomes a readable chain, not a score.
3. **Outline-digest drift check** (finding 18, still open). The skeleton records the outline digest it was cut from;
   flag a stale skeleton when the accepted outline's digest differs, and define re-acceptance after a substantive
   outline edit. For the dual pass, merge by `basis` citation first (same `source#locator` ⇒ same item), assign ids
   after merge — independent passes cannot mint shared ids.
4. **Byte-stable `graph` dump.** With D-GRAPH-STATE in-memory (ADR 0003 D01), the deterministic sorted dump is the
   only review surface for relations (study-graph §4 byte-stability). Pin byte-stability in R14 so a relation diff is
   readable noise-free; a churning dump buries the real change.
5. **Cheap plan reports** (stdlib, report-only, no scheduler change): longest hard chain against the weeks remaining
   (feeds by-date feasibility, A2); hub list — in the reference corpus the most-required "unit" is a vocabulary page,
   i.e. a missing section root wearing a hard edge; revision adjacency — an overdue `requires`-neighbour of a revised
   unit surfaced in the same sitting (the ladder stays per unit, §11).
6. **Term-import-line check** (optional, report-only). The reference corpus already writes vocabulary import lines —
   the one declarative relation its tooling validates. Parsing them as vocabulary-dependency reports needs no new
   syntax and moves no fingerprint; it is the cheap half of the self-explaining check before A8 lands.

### Post-pilot deltas — priority order, each closes a named defect

1. **`claim` nodes + `states`/`supported_by`/`depends_on`.** The inventory already supplies nodes and intra-unit
   dependencies; the delta adds support edges and cross-unit claim dependency. Payoff: countable review coverage
   (claims with zero / one / ≥N lines of support), R4 corroboration as a graph query, the optional claim register as a
   projection rather than a second file to sync (D-CLAIMS). And **stamp-by-node-set**: the stamp already records
   evidence ids per accepted claim, so the reviewed set exists; the delta adds the tool-computed *affected* set over
   support and dependency edges — the blast radius shown before the human classifies editorial/substantive
   (graph-pipeline §A.4). Gate condition 10's tool-computed hunks become claim-precise.
2. **`term`/vocabulary + `uses`/`defines`.** The self-explaining path check (study-graph §7, property 4): whatever a
   unit uses, it or an earlier unit in the plan's order defines — a property of the graph *against the order*, checked
   at every plan build. Reader tooltips and backlinks from the same projection the plan reads, so they cannot
   disagree. Pre-pin the A8 decisions: marker map role→**set** of markers (contract data, language-independent);
   anchor = identity, locator = position; provisional `source`-origin ids for legacy units, upgraded on re-review;
   aliases exact-after-normalisation, ambiguity resolves to neither and is reported; `variant_of` with domain context
   (cross-theme prerequisite edges already exist, so a theme-only vocabulary would split the graph against the
   material). Keep the **third staleness axis** (graph-pipeline §A.3, D-STAMP-INPUTS / D-VOCAB-REOPEN): a vocabulary
   admission changes recognition at an unchanged content digest, so it re-runs mechanical checks, never content
   review; the stamp binds check-input digests. v1's `digest-basis-changed` is the precedent to extend.
3. **`value`/`computed_by`.** `evidence-changed` already reopens a claim when a bound generator or input digest
   changes (§8) — detection exists without graph nodes. The delta adds the value-match edge: a stated number bound to
   its generator and tolerance, the *wiring* checkable in the stdlib core, reproduction only in `[charts]`, two
   results reported separately and never merged into one green (study-graph §9.2). Claim-type-relative: optional
   kinds, descriptive units report N/A, coverage never penalises their absence.
4. **`outcome`/`assesses`.** By-date feasibility names lost **outcomes**, not files; a prerequisite-closed cut is a
   downward-closed set over `requires`. Until outcome nodes exist, the outline item's intended outcome is the proxy.
5. **`variant_of`.** Revision report: a variant pair revised apart is how a learner quotes the wrong convention;
   surface both in one sitting. Report only — the ladder does not learn.

### Coverage as a typed path — the unifying view

```text
source entry → outline item → skeleton claim → article claim → evidence
 (TOC card)     (basis)        (inventory id)   (azvedi:claim)   (rung / line ids)
```

v1 checks the first hop (similarity; fix 1 makes it citation-first) and the last (the ladder); the middle hops now
exist as data (inventory + article markers) but are not yet graph edges. Each hop promoted to a typed edge turns
coverage from reviewer attention into a countable fact — and the same chain walked backwards is the change-impact
path: a source change reaches the affected claims and units by computation, not by prose judgement.

### Guardrails — must not be lost

- No full ontology now (ADR 0003 D02 grounds): each delta earns its maintenance through pilot measurement and lands
  as a separate spec delta.
- In-memory projection stays (D01); no graph database, query language or new core dependency; no embedding-derived
  edges.
- Proposals do not order (D-PROPOSALS); navigation links are not order edges; similarity is not a relation; no
  `related` catch-all (study-graph §3.2).
- Declarations arrive on write or re-review, never a bulk pass (the fingerprint migration constraint); the
  inventory's TOML block lives inside the reviewed digest.
- Descriptive material is first-class: `value`/`computed_by` optional, every mechanical check claim-type-relative.
- The graph computes the blast radius; the human classifies editorial vs substantive — the graph never decides the
  class (study-graph §10).
