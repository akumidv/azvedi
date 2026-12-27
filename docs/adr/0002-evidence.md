# ADR 0002 — Evidence: offline review, corroboration, claims and freshness

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §8. Blocks are accepted commitments; open questions stay in the design.

A stamp needs accepted evidence for every outcome-required claim. Evidence is graded by kind (E1–E7) and by the rung of
the escalation ladder the claim rests on (R0–R5). Five choices decide when a review without network access can still
stamp, when agreement between secondary sources may stand in for a canonical original, how much of a source the
reviewer must read, how the claims that need evidence are enumerated, and how evidence that changes at its source is
detected.

<a id="d01"></a>
### D01 — Offline review by per-claim access

Decision-ID: DEC-0002/D01 · Code: D-OFFLINE

- **Scope:** whether a review report with `network: no` can support a stamp.
- **Premises:** the reference project (`exam_preparing`) requires `network: yes`, which does not prove any source was
  opened and blocks valid local evidence (Grounds); local copies and private corpora carry sha256 and identity records
  (§8 rungs R1/R2).
- **Choice:** an offline review is acceptable exactly when every outcome-required claim has an R0–R4 row whose evidence
  the reviewer opened locally (access as derived by the driver, [0001 D05](0001-trust-loop.md#d05)); each local file's
  sha256 was re-verified at review time; each R1/R2 copy's identity was established earlier; every time-sensitive
  claim's evidence is within its refresh cadence (D05); every computed claim has a passing E5 rerun record (the
  execution of record); the report is not contaminated. `network` becomes informational.
- **Alternatives rejected:** (b) the reference's blanket `network: yes` requirement — proves nothing about what was
  read and rejects sound local evidence.
- **Consequences:** the stamp gate checks the six conditions mechanically and names the failing condition and key; the
  report header carries `evidence_access`; a key skipped on a machine without the corpus cannot count as opened; bound
  ids use full sha256 — R0 web `key@retrieved#sha256` of the fetched copy, R1 `key@version#sha256` — and `sha8` is
  display only.
- **Reconsider if:** a pilot review passes all six conditions yet misses a defect that an online check would have
  caught.
- **Links:** design §7, §8; spec [R11](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — Corroboration by claim class and count

Decision-ID: DEC-0002/D02 · Code: D-CORROBORATE

- **Scope:** rung R4 — independent secondary accounts (E6) as evidence when no original is inspectable.
- **Premises:** some stable definitions have no single canonical source; the reference's flat ban on corroboration
  blocks them, and the earlier unrestricted agreement rule of this design is not checkable (Grounds); idea-only
  sources (E7) never count (§8).
- **Choice:** E6 counts only for claim kinds the contract allows (defaults in the §8 table: definitions and conventions,
  practice observations, "commonly attributed to"), and only with at least N independent lines, N = 2 by default and
  tightenable per theme; copies of one source share a `line` id. R4 on `web:` keys needs an online check.
- **Alternatives rejected:** (b) no corroboration path — the reference's flat ban, which leaves stable definitions
  without any acceptable evidence.
- **Consequences:** the stamp gate counts distinct `line` ids and refuses R4 for formulas, numeric results and product
  behaviour; each R4 line is bound by its own `key@version#sha256`; the article carries `label.corroborated`; the
  claim-kind table and N are contract data.
- **Reconsider if:** reviews show corroborated definitions are wrong at a rate that independent lines did not prevent,
  or a theme needs N above what its sources can supply.
- **Links:** design §8; spec [R10](../specs/azvedi.spec.md).

<a id="d03"></a>
### D03 — A tool-verified card with context suffices; the riskiest kinds need a span

Decision-ID: DEC-0002/D03 · Code: D-CARDS

- **Scope:** how much of a source the independent reviewer must read to judge support for an outcome-required claim,
  and what a quote card is made of.
- **Premises:** a quote card is verified by the tool against the cached copy and carries a few lines of context on
  each side (§16); context a worker writes can be selective; the reference project (`exam_preparing`) has the reviewer
  open the full source for every claim, which dominates review cost.
- **Choice:** (a) a tool-verified quote card with its context suffices for the reviewer's support judgement; the
  reviewer requests a span when in doubt or when the card cannot show the claim's conditions. An outcome-required
  claim of a kind that allows no corroboration (formula, numeric result, product or library behaviour) needs at least
  `span`. A worker returns only `claim_id, key, version, locator, quote`; the tool resolves the locator to a bounded
  window (the named section, or ±N lines, N from the contract, default 20), requires exactly one normalised occurrence
  of the quote in the window, derives `context_before`, `context_after` and the span offsets from the cached copy, and
  records its full sha256. Each sources-checked row's `access` (`card|span|full`) is derived from the spans the driver
  served ([0001 D05](0001-trust-loop.md#d05)).
- **Alternatives rejected:** (b) the reviewer opens the full source for every outcome-required claim — the reference's
  current cost, with no added check over a tool-verified quote plus its context; (c) a card always suffices — a
  two-line excerpt can drop conditions stated elsewhere, and the highest-risk kinds need the span.
- **Consequences:** the stamp gate refuses an outcome-required formula, numeric or product-behaviour row whose
  `access` is `card`; the report shows what the reviewer actually read; a quote that occurs zero or several times in
  its window is rejected before any model reads the card.
- **Reconsider if:** reviews show card-only acceptances of allowed kinds missing conditions that a span would have
  shown.
- **Links:** design §8, §16 rule 3; spec [R23, R24.6](../specs/azvedi.spec.md).

<a id="d04"></a>
### D04 — A machine claim inventory in the skeleton, bound by markers

Decision-ID: DEC-0002/D04 · Code: D-CLAIMS

- **Scope:** how the claims that need evidence are enumerated, and where a claim's kind and obligations are declared.
- **Premises:** the stamp gate needs every outcome-required claim to have an accepted row
  ([0001 D04](0001-trust-loop.md#d04)); a gate over claims nobody listed fails open; a row that declares its own claim
  kind can choose the kind that lets it pass.
- **Choice:** the skeleton (`brief.md`) carries a TOML block (its first ```toml fence) of `[[claim]]` entries: `id` (ASCII),
  `kind` (claim kind of §8), `outcome_required`, `planned_evidence` (E1–E6), `time_sensitive`, `section` (rubric
  marker id), optional `depends_on` (claim ids) and, for a claim planned at E5, `execution = "<id>"` (its
  `[[execution]]` record in the same block: `command` and, per number, `label` — the text printed right before it —,
  the `value` the article states and a `tolerance`). The article binds a citation to a claim with an ASCII marker
  `<!-- azvedi:claim <id> -->` next to it. Sources-checked rows reference `claim_id`; kind, `outcome_required` and
  `time_sensitive` come from the inventory, never from the row. The independent reviewer confirms the inventory is
  complete for the outcome (`inventory_complete`); a missing claim is a finding.
- **Alternatives rejected:** (b) the reviewer identifies claims from the prose — not enumerable by a tool, so the gate
  fails open; (c) a mandatory separate claim register — duplicates the skeleton (the register stays optional,
  [0004 D01](0004-migration.md#d01)); (d) execution records in `study.toml` with a tolerance and no expected value — a
  rerun could pass while the article states another number.
- **Consequences:** `check` parses inventory and markers and fails an article marker with no inventory entry, an
  outcome-required claim with no marker, a duplicate id, or an E5 claim whose `execution` id is missing or
  undeclared; the record sits with the unit, so its digest covers it and the contract does not grow per unit; `depends_on` feeds the impact set of a change review
  ([0001 D06](0001-trust-loop.md#d06)).
- **Reconsider if:** marker upkeep becomes a dominant authoring cost.
- **Links:** design §8, §17; spec: see design §8.

<a id="d05"></a>
### D05 — Declared refresh cadence for time-sensitive evidence

Decision-ID: DEC-0002/D05 · Code: D-FRESHNESS

- **Scope:** how a stamp reacts when evidence behind a time-sensitive claim changes or ages at its source.
- **Premises:** a bound id names the bytes reviewed, not the live source; nothing re-fetches a cached copy unless
  asked, so a stamp would outlive a changed source; parsed tokens are language-neutral (design §4).
- **Choice:** the contract declares a refresh cadence in days per key scheme (`[evidence.refresh]`); a claim marked
  `time_sensitive` in the inventory (D04) needs a declared cadence for its keys. `azvedi sources refresh` refetches; a
  changed sha256 derives `evidence-changed`, and an elapsed cadence without a refresh derives `evidence-stale`. Time
  sensitivity is a declared flag, never detected from wording.
- **Alternatives rejected:** (b) require "as of" wording for time-sensitive claims — wording detection contradicts
  language neutrality (design §4); (c) no cadence — a stamp survives a changed live source silently.
- **Consequences:** `check` fails a time-sensitive claim whose keys have no cadence; `evidence-stale` is not `verified`
  for `--verified-only` plans; both states reopen only the affected claims through an `evidence` review
  ([0001 D06](0001-trust-loop.md#d06)); the offline gate requires evidence within cadence (D01).
- **Reconsider if:** refetching costs more than the changes it detects.
- **Links:** design §6, §8, §11; spec [R5, R11](../specs/azvedi.spec.md).

<a id="d06"></a>
### D06 — A claim names its sources in the skeleton

Decision-ID: DEC-0002/D06 · Code: D-CLAIM-SOURCES

- **Scope:** where the source a claim rests on is declared for the tool.
- **Premises:** the inventory (D04) records the kind of evidence, not the source; of the 27 source-backed claims of
  the four units with a brief in the reference, 10 have a key or a tag in the claim's paragraph, the others do not:
  many name the source in words, which a tool cannot resolve.
- **Choice:** a `[[claim]]` entry may carry `sources`, a list of source keys. `check` fails a malformed key and a key
  the article does not cite, and gives a note, not an error, for claims planned at E1–E3 or E6 without `sources`.
- **Alternatives rejected:** (b) a key or a tag required in the claim's paragraph — rewrites most claims and makes the
  text harder to read; (c) no declaration — only the reviewer can tell which source a claim rests on.
- **Consequences:** the key stands in the article and in the skeleton, and `check` compares the two; a review can serve
  each claim its own source; the tool does not see whether the prose names the source next to the claim, so the
  reviewer still checks that. [D07](#d07) closes this for an article with a numbered source list.
- **Reconsider if:** authors leave the field empty in most new units.
- **Links:** design §8; spec [R29](../specs/azvedi.spec.md).

<a id="d07"></a>
### D07 — A statement taken from a source carries the source's number

Decision-ID: DEC-0002/D07 · Code: D-CITE-FORM, D-CITE-OLD

- **Scope:** how the text of an article refers to its sources, and what happens to articles written before the rule.
- **Premises:** keys stand in a list at the end, and each author names a source in the text in their own words; in the
  reference none of the 62 articles with source keys numbers them. A reader cannot tell which sentence is taken from a
  source, which was checked against it and which is the author's own.
- **Choice:** D-CITE-FORM (a): plain text `[1, §12.2.4]` right after the statement — the number of the source and the
  place in it. The part marked `sources` is a list numbered from 1, one source one number in the article and its answers,
  and each entry carries the key. Several sources are `[1], [3]`: `[1, 3]` cannot be told from an interval. The author's own
  reasoning or calculation carries no number; its sourced premises do. A new source takes the next number. Suggested
  reading that the text does not use stands apart, without numbers. `check` compares the numbers, the list and
  the `sources` of each claim.
  D-CITE-OLD (a): a new article is written this way; an older one at its next rework, and until then `check` gives one note.
- **Alternatives rejected:** a link in every reference, `[[1]](#src-1)` — litters the source text and needs an anchor per
  entry; Markdown footnotes — the number is not in the source text, and the list lands at the end of the page, outside
  its section; converting all articles at once — a large edit and a new review of every verified one; never converting
  the old ones — two forms for good.
- **Consequences:** D06 rejected a key or a tag in the claim's paragraph because it hurts reading and rewrites most
  claims: a short number does not hurt reading, and D-CITE-OLD spreads the rewriting over edits that happen anyway. A
  number shows where a statement was taken from; whether the source supports it stays the reviewer's judgement.
  Numbering a verified article changes its text, so it needs a change review. Removing a source renumbers one entry: the last
  one takes the free number.
- **Reconsider if:** the numbers go wrong in edits often enough to need a tool that assigns them.
- **Links:** design §8; spec [R42](../specs/azvedi.spec.md).

<a id="d08"></a>
### D08 — A useful source nobody could open stays in the article, marked

Decision-ID: DEC-0002/D08 · Code: D-SRC-WINDOW, D-SRC-LABEL, D-SRC-INDIRECT

- **Scope:** sources that refuse the agent: when the learner is asked, how the article shows them, what they support.
- **Premises:** in the reference a worker returned five such sources before the article was written, one as the likely best
  explanation; the article was written without them, no state was recorded, and only a line in the chat named them.
- **Choice:** D-SRC-WINDOW (a): the project names the browser window it shares with the learner, `[sources].browser`; empty means none.
  A source is first sought without the learner: the local library, the project's copies, an open copy, an ordinary request. What is left is
  shown to the learner **before the article is written**, with what each is needed for, and opened together one page at a time; the
  learner may put it off.
  D-SRC-LABEL (a): a source not read has a number in the common list, its entry starts with the project's label ("not verified") and says
  what it is needed for and what stands in the way; the text writes the label in place of the page, `[5, not verified]`. Once it is
  read, the page replaces the label and the number stays.
  D-SRC-INDIRECT (a): what is known at second hand is labelled "indirect", with the way: quoted by a source that was read, an abstract, another
  version, a catalogue entry. A required claim never rests on a labelled source alone: it needs one that was read, which may be
  the one that quotes the original.
- **Alternatives rejected:** asking after the draft — the article is then reworked; a separate list with its own numbers — a
  verified source would move and change its number; indirect evidence as enough for a claim — "verified" would mean less.
- **Consequences:** a review needs no copy of a labelled source and gives no evidence row for it. An abstract that was read is an excerpt (E3) and
  supports what it says; a search result proves only that the work exists.
- **Reconsider if:** labelled entries stay unread for long and crowd the lists.
- **Links:** [D02](#d02), [D07](#d07); [sources-with-user](../design/sources-with-user.md); spec [R43](../specs/azvedi.spec.md).

<a id="d09"></a>
### D09 — The article links a source's address; the link to a local copy is made where it is shown

Decision-ID: DEC-0002/D09 · Code: D-LINK-WEB, D-LINK-LOCAL

- **Scope:** how a reader gets from a source entry to the source.
- **Premises:** an article is read in an editor, on a code host and in the reader. A copy exists on one machine only: the folder of copies is out
  of git and the books lie in another repository, so a path written in the article is dead everywhere else.
- **Choice:** D-LINK-WEB (a): the title of an entry is a link to the source's address, `[Title](https://…)`; an address in angle brackets
  is accepted too. The address of a `doi:`, `arxiv:`, `ssrn:`, `git:` or `web:` key follows from the key; for a book it is the page of
  the publisher or author. `check` notes entries without a link.
  D-LINK-LOCAL (a): the article holds no path to a copy. azvedi finds the copy by the key: `azvedi sources open KEY` for a terminal, and a
  machine-readable list of a unit's sources from which a reader adds "local copy" where the file exists.
- **Alternatives rejected:** a relative link to the copy in the article — broken outside this machine; both — the same defect stays.
- **Consequences:** an editor and a code host show no local link. A reader serves a copy only by a key the article cites, never by a path, and
  by default not over a network, since copies may be paid books. A copy opens at a page only when the page of the file is
  known: the printed number often differs.
- **Reconsider if:** the material is read mostly in an editor.
- **Links:** [D07](#d07), [D08](#d08); spec [R44](../specs/azvedi.spec.md).

<a id="d10"></a>
### D10 — In the shared window the agent does not wait where it can see for itself

Decision-ID: DEC-0002/D10 · Code: D-SRC-WATCH, D-SRC-DOWNLOAD

- **Scope:** what the agent may do without the learner's word while sources are opened together. Extends [D08](#d08).
- **Premises:** the first use with the learner stood still twice for each source: for "I passed the check" and for "yes, save it".
- **Choice:** D-SRC-WATCH (a): while the learner passes a site's check the agent looks about every 15 seconds at the title and the address of the
  tab in the list of tabs, not at the page; it goes on when the check is gone, and after 5 minutes waits for the learner's word. A
  sign-in always waits for that word, since a title does not tell whether it is finished.
  D-SRC-DOWNLOAD (a): an openly available file is saved and registered at once, announced in one line, and the next source is opened. A
  paywall is not bypassed, and terms are accepted in the learner's name only after asking.
- **Alternatives rejected:** a word from the learner after every check and before every file — the work waits for them.
- **Consequences:** a title may change before the check ends, and the agent then goes back to watching; a file nobody needs may be saved. A
  copy fetched by an ordinary request is registered with `--via download`.
- **Reconsider if:** a site treats the watching as automation, or needless copies pile up.
- **Links:** [sources-with-user](../design/sources-with-user.md); spec [R38](../specs/azvedi.spec.md).

<a id="d11"></a>
### D11 — A claim is written out in the plan

Decision-ID: DEC-0002/D11 · Code: D-CLAIM-STATEMENT

- **Scope:** the claim inventory of the plan. Extends [D04](#d04).
- **Premises:** the plan held only an id such as `embargo-side`, so whoever compared an article with it guessed the claim from the id; a planner
  wrote the texts into comments.
- **Choice:** (a) an optional `statement`: the claim in one sentence with its conditions. `check` prints one note for a plan that lacks some.
  The `value` of an expected number may be left out until the code exists: `check` reports it as an error, and no review starts before it is filled in.
- **Alternatives rejected:** (b) required — every existing plan fails at once; (c) no field — the comparison goes on guessing.
- **Consequences:** the sentence stands in the plan and in the article and may drift; the reviewer compares them. A changed statement is a changed claim.
- **Reconsider if:** old plans without the text make comparisons fail.
- **Links:** spec [R51](../specs/azvedi.spec.md).

<a id="d12"></a>
### D12 — One file of a code repository may be copied for a review

Decision-ID: DEC-0002/D12 · Code: D-SRC-GIT

- **Scope:** `git:` keys in `azvedi sources add`.
- **Premises:** a review reads local copies, and `sources add` refused `git:` keys, so the trial wrote the row by hand.
- **Choice:** (a) `sources add` takes one file at the commit the key pins; `--partial` names its path in the repository. The copy stays in the
  project's source cache, out of git.
- **Alternatives rejected:** (b) reading it from a local clone — more code, and a clone on every machine.
- **Consequences:** the tool cannot see that the file is the one at that commit; the author vouches for it. `sources add` also records a mirror
  (`--mirror URL`) and notes a copy with little text, since a publisher's announcement was once registered as the paper.
- **Reconsider if:** claims need several files of one repository.
- **Links:** spec [R52](../specs/azvedi.spec.md); [sources-with-user](../design/sources-with-user.md).

<a id="d13"></a>
### D13 — The plan holds a table of topics that a command can check

Decision-ID: DEC-0002/D13 · Code: D-PLAN-TOPICS

- **Scope:** the coverage map of one article in `[plan]`. Replaces the free lines `theses` of [0005 D09](0005-packaging-attachment.md#d09) in new plans.
- **Premises:** `check` passed an article whose plan lacked several topics it needed, and adding them afterwards cost about as much as writing it. In
  seven plans made with a coverage map the commonest gap was a topic marked as required about which no claim said anything.
- **Choice:** (a) `[[plan.topic]]` with `topic`, `treat` (`required`, `brief`, `elsewhere`, `left-out`), the ids of its `claims`, and optionally `lead`, the
  probable source from memory. `check` refuses a required topic without a claim, an unknown claim id, `elsewhere` without `unit` and `left-out` without `why`; a
  unit that does not exist and a claim no topic names are notes. Plans with `theses` stay valid.
- **Alternatives rejected:** (b) the table beside `theses` — the same thing is written twice; (c) only a sentence in the method — nobody notices the
  gap again.
- **Consequences:** the command sees the link and not whether the claim treats the topic; that is judged by whoever accepts the plan and by the reviewer.
  A topic missing from the table altogether is not seen either.
- **Reconsider if:** claims are written only to satisfy the command, or required topics turn out to need no claim.
- **Links:** [0007 D01](0007-scope-and-review-independence.md#d01), who writes the plan; spec [R53](../specs/azvedi.spec.md).
