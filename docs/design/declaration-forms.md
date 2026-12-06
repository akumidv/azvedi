# Declaration forms — concepts and computed material

> **Superseded as current truth by [azvedi.md](azvedi.md).** Kept as research and rationale; where it disagrees with azvedi.md, azvedi.md wins.

Status: **design draft for the owner's decision.** Answers the two open design tasks of
[study-graph.md](study-graph.md) §9.1 (A8) and §9.2 (A9). Nothing here is implemented. Every
recommendation below is a *draft position*, not a decision; the open decisions (§D) are the
owner's. Read with [initial-design.md](initial-design.md) (§2 evidence/status, §3 stdlib core,
§4 boundary, §6 plans) and the [project review of 2026-12-06](../review/2026-12-06-project-review.md)
(fingerprint mechanics, gaps A10–A16; plan gaps A2–A7).

**Standing constraint (owner): material is not all computed.** Purely descriptive
topics — no program, no formula — are first-class. Every mechanical layer below is
**claim-type-relative**: the [learning method](learning-method.md) describes the applicable support paths; `value`/`computed_by` are
optional kinds, absent for descriptive units; a check that demands a generator for a descriptive
claim is a defect, not a gate. Coverage metrics never penalise the absence of computed evidence.

**Migration constraint (study-graph §8, initial-design §5).** A declaration lives *inside* the
reviewed digest (D-PREREQ-FORM: an edge a reviewer must see cannot sit in excluded metadata).
Adding one changes the fingerprint, so declarations arrive **when material is written or
intentionally re-reviewed, never as a bulk pass**. Legacy material is parsed without declarations
(provisional `source`-origin ids) and upgraded opportunistically. The form must be piloted (M0)
before it is required.

---

## A. Shared infrastructure (both parts plug into this)

Three pieces are owned once and reused by concepts, computed material, the digest (A10), the
inferred-edge quote check, and name resolution. One owner per fact.

### A.1 Normalisation (answers review G5; task A10)

A single deterministic spec, language-aware, **exact — never fuzzy**:

- Prose: Unicode NFC; line endings → `\n`; preserve Markdown line structure and hard breaks. Strip trailing whitespace only where it has
  no rendering or semantic effect. Case-fold for alias matching only (`str.casefold`, Unicode-aware),
  **not** for the digest (case is content).
- Code (fenced/inline, `*.py`, generators): **byte-for-byte**, no normalisation — whitespace is
  significant.
- The same spec serves: the unit digest (A10), the verbatim-quote check of `inferred` edges
  (study-graph §3.3), term/alias recognition (§B), and name resolution levels (§B.4). Divergent
  rules would make the quote check false-fail; pin once.

Open: whether case-fold is locale-independent (recommend yes — deterministic across machines).

### A.2 Stable anchors (answers review G2/G4; the addressing problem)

Identity must survive edits. A positional locator (heading text, line number) drifts on any
edit and would churn the graph and misfire the blast-radius computation. So:

- **Identity = a declared stable anchor**, admitted to a registry or printed in the source
  (rule 2: id from a path, a registry entry, or a fact printed in the source — never model-invented).
- **Locator = the current position**, resolved at build time, stored as support, never as id.

Anchor syntax is an **open decision (D-ANCHOR)** because the corpus has *no* id form today
(study-graph §3.1: no `{#id}`, no `<a id>`, no numbering for rules). Candidates:

| Option | Form | Note |
|---|---|---|
| attr_list | `{#id}` on a heading / list item | Python-Markdown `attr_list` extension; **verify the reader stack enables it** before pinning (reader extras: markdown, pymdown-extensions) |
| package span | a package-defined token the reader renders invisibly | no dependency on a markdown extension; must be defined and rendered |
| HTML anchor | `<a id="…"></a>` | universally rendered, but noisy in prose |

Recommendation (draft): the least-invasive form that the reader stack provably renders, verified
at M0; reuse the corpus's existing `**term** [перевод]` line and `## Термины` section as the
carrier rather than inventing a new block. A unit without an anchor gets a **provisional
`source`-origin id** derived deterministically from its printed name/address (allowed by rule 2),
upgradeable to a declared anchor on re-review; an ambiguous provisional name resolves to neither
and is reported.

### A.3 Marker map (D-MARKER-FORM; language-independent parsing)

The build finds structural blocks by a **contract-declared map `role → set of accepted markers`**,
shipped with package defaults for the template, project-overridable:

```toml
[markers]
prerequisites = ["**Prerequisites:**", "**Пререквизиты:**", "**Перед разделом:**"]
terms         = ["## Термины"]
verification  = ["## Как проверено"]
run           = ["## Как запускать"]
sources       = ["## Статьи и материалы"]
import_terms  = ["Определения терминов:"]
```

Why a **set** per role: study-graph §2 measured one corpus stating prerequisites under two
*disjoint* labels (45 + 43 articles) plus a third at section level. A parser keyed to one string
silently loses half the layer — worse than an error. The map is **data, not parser logic**, so the
parser stays language-independent (initial-design §2.3: material language is the learner's
choice). Inline machine markers are used **only where a role has no natural prose** (e.g. a claim
anchor); the map reads existing prose labels, it does not force learners to write machine syntax.

Facet labels (`Горизонт: …`, `Классы активов: …`) are declared **attributes/display facets, never
edges** (study-graph §9.1 "what is not order").

---

## B. Part 1 — concept declaration (study-graph §9.1, A8)

### B.1 Identity owner: the project vocabulary

Recommendation (draft): **the vocabulary is the identity owner** — project state, human-admitted,
`tomllib`-readable. A term entry carries: canonical `id`, an **alias set** (exact-after-normalisation,
including translations), **domain membership**, and definition pointer(s).

- In-article declaration (the existing `## Термины` line, found via the marker map) links to the
  vocabulary id **by declared anchor if present, else by exact-normalised name within domain**.
- The corpus already pairs a name with its translations (`**term** [перевод]`) and italicises later
  uses — **reuse this as the recognition mechanism**, do not invent one.
- A model may *propose* a term or alias; it stays a proposal until a human admits it to the
  vocabulary (rule 2). A proposal is never a key.

Rejected alternative: term id = positional anchor of its definition alone — drifts (G2), and makes
cross-file/cross-theme identity impossible.

### B.2 Synonyms

Alias set per term, matched **exactly after normalisation** (A.1). A name claimed twice at one
resolution level **resolves to neither and is reported**, never picked (study-graph §4). No fuzzy
rule: a rule that merges two terms differing by a letter also merges two different things.
Translations are aliases (the corpus already pairs EN + Russian).

### B.3 Domains (the `variant_of` domain answer)

Recommendation (draft): **multi-domain membership, explicitly declared.** A term belongs to one or
more themes. Rationale: study-graph §2 measured **38 % of prerequisite edges crossing theme
boundaries** — a theme-only vocabulary would split the graph along a line the material does not
respect.

- A theme-scoped term may shadow a global one **only by explicit declaration**, never silently.
- Two themes defining the same term under different conditions → **`variant_of` with domain
  context** (the evidence rules already expect variants taught with their contexts, initial-design
  §2.4). This is where `variant_of` gets its domain answer.
- Resolution order: explicit domain-scoped id > global id; ambiguity reported.

Open (D-DOMAIN): vocabulary layout — one project-wide registry vs per-theme files merged at build
(recommend per-theme files merged, mirroring the rules map; one owner per theme's vocabulary).

### B.4 Recognition in running prose

Exact alias match after normalisation (A.1); the italic convention is a reusable hint, **not
required** (descriptive topics may not italicise). Guessing is forbidden: an unmatched use is a
`gap` (term used, never defined), **subject to the theme's declared vocabulary policy** — see B.5.
Name resolution levels (study-graph §4): id → title → file name; a later level never overrides an
earlier one; a name claimed twice at one level resolves to neither.

### B.5 The stamp gate is relative to the vocabulary policy (answers review G3)

The reference corpus has one central glossary. Themes without a glossary can require local definitions
or explicit imports. The check therefore needs to distinguish a missing definition from a missing glossary.

Recommendation (draft): the check is **relative to the theme's declared vocabulary policy** in the
rules map. "Used but never defined" is a blocking gap **only where the theme requires definitions**;
a theme without a central vocabulary can still require a local definition or an explicit import.
Where policy does not require definition declarations, the check reports coverage. This
keeps the gate consistent with the rules map and with the descriptive-material constraint.

### B.6 Ownership, growth, import

- A human admits a term to the vocabulary; a model proposal becomes accepted only through review
  (rule 2). The corpus precedent worth copying: the explicit import line
  (`Определения терминов: [02.01](…)`, 29 articles) is the one declarative relationship a tool
  already validates — reuse it: a unit **imports a vocabulary domain** via a declared import line
  (marker map), and the tool validates the target, bad targets included.
- Growth follows migration (§8): new terms arrive on write/re-review, never bulk.

### B.7 Outcome and claim addressing (answers review G2/G4)

The same anchor mechanism (A.2) extends beyond terms/rules:

- **outcome**: the `> Зачем спрашивают…` blockquote carries a stable anchor (or unit-level
  `unit-id#outcome`). Until declared, **route closure runs over units** (addressable today), with
  outcomes as attributes — the interim study-graph §6 needs (G4).
- **claim**: a key claim carries a **stable declared anchor**; `claim id = unit + anchor`, locator
  resolved at build. This fixes G2 (locator drift churning the graph and the blast radius).
- **rule** (formula/scoped statement): a declared anchor — the addressing problem §9.2 shares.

---

## C. Part 2 — computed material verifies the prose (study-graph §9.2, A9)

**Applies only to computed claims.** A descriptive unit has no `value`/`computed_by` layer; its
claims run through `supported_by → source` with a verbatim quote (B.4, study-graph §3.3). Every
check below reports **N/A (descriptive)** for such units, never a failure (G1).

### C.1 Which numbers/formulas are nodes

The design's **key-claim test** decides (would changing it change what the learner understands,
answers, calculates or does). Mechanical companion: **a figure/number quoted in the article that
no generator emits** is flagged as an unsupported computed claim. Addressing comes from §B.7
(declared anchor on the rule/value); today a formula has no address — this part owns it together
with §9.1.

- `value` id = unit + anchor (+ optional series key for a chart series).
- `rule` id = unit + anchor.
- `artifact` id = path (generator module, data file, chart page).

### C.2 Declaration form (reuse the corpus's existing blocks)

The corpus already writes this work down: `## Как проверено` (61 articles) states which module with
which asserts, which hand recomputation, which tolerance, which figures reproduced from a pinned
source; `Границы проверки` (14) names where the check stops; `## Как запускать` (194) states the
command; figures carry a prose kind label (`сценарий`/`прокси`/`реальные данные`).

Recommendation (draft): the computed binding is declared **in the existing `## Как проверено`
block** (marker map), machine-readable, carrying:

```text
value anchor → { generator: <artifact path>, inputs: [<data path + hash>…],
                 seed: <int|none>, version: <pinned rev>, tolerance: <declared>,
                 kind: scenario|proxy|real }
```

The article's stated number carries the stable anchor linking it to the `value` node. The
`## Как запускать` command is the reproduction recipe (`source` origin). Prose explanation stays
for the learner; the checker reads the declared fields.

### C.3 "The same calculation" across regeneration

Inherit the corpus policy (study-graph §9.2): **generator modules and `.csv` inputs sit INSIDE the
unit fingerprint; generated `.html`/`.png` pages sit OUTSIDE; previews named `<page>_<i>.png`.**
"Code is content, output is a derived artifact" is existing policy, not new.

`computed_by` support record = {generator path, input hashes, data-snapshot id, seed, version,
tolerance}. This is the evidence-ID dimension of the fingerprint (review A14): a generator edit
changes the digest → substantive path; a regenerated output alone does not change the digest but
changes the produced value → reverse-edge detection (C.5).

### C.4 Matching stated vs produced: tolerance must be declared

The corpus states tolerances as `10⁻²`-style text and "допуск — последний знак таблицы" — a
convention a checker **cannot parse**. Recommendation (draft): tolerance becomes a **declared
machine-readable field** (absolute/relative numeric, or an explicitly encoded last-digit rule).
Prose may keep the human explanation; the checker reads the declared value. Matching modes: exact,
absolute tolerance, relative tolerance, declared last-digit. Open (D-TOL): the encoding.

### C.5 The reverse edge — the actual prize

On regeneration, compare produced vs asserted within tolerance; a mismatch **reopens the specific
claims that quote the value** — initial-design's rule ("a change to the supporting edition, data,
or code can require this path even when the Markdown stays identical") made **automatic in
detection, human in decision** (study-graph §10: the graph never decides editorial/substantive).
`status` derives "changed after review" for the affected claim/unit; the owner triages.

### C.6 The stdlib split — two results, never one green

- **`check` (stdlib core)** proves a claim is *wired*: generator referenced, inputs present, value
  declared, tolerance declared. Runs in CI before any extra.
- **`charts verify` (`[charts]` extra)** proves the generator still *emits* that value within
  tolerance.

Reported **separately, never merged into one green** (study-graph §9.2). A descriptive unit reports
"wired: N/A (descriptive)". This is the same honesty as the fingerprint's derived status.

### C.7 Migration

Computed declarations arrive on write/re-review (§8). Existing `## Как проверено` prose is parsed
via the marker map as `source`-origin support without a machine binding (provisional), upgraded
opportunistically; no bulk pass, no fingerprint moves on legacy material.

---

## D. Open decisions (owner)

| Code | Question | Draft position |
|---|---|---|
| D-ANCHOR | anchor syntax (`attr_list` `{#id}` / package span / HTML `<a id>`) | least-invasive form the reader stack provably renders; **verify reader support at M0** before pinning |
| D-VOCAB | vocabulary layout: one project registry vs per-theme files merged | per-theme files merged at build, mirroring the rules map |
| D-DOMAIN | shadowing of a global term by a theme-scoped one | explicit declaration only, never silent; ambiguity reported |
| D-CASEFOLD | locale-independent case-fold for alias matching | yes — deterministic across machines |
| D-RECOG | is the italic convention required for recognition | no — a reusable hint; exact alias match is the rule |
| D-GATE | "term used never defined" blocking relative to vocabulary policy | relative to the theme's declared policy (B.5); absolute only where the theme requires definitions |
| D-TOL | tolerance encoding for computed values | declared machine-readable field; prose convention insufficient |
| D-SERIES | chart series: one `value` node per series vs one per chart | per series when a series carries a key claim; else per chart |
| D-REPRO-CADENCE | extras reproduction run: CI vs on-demand | on-demand + before stamp of a computed unit; CI core proves wiring only |
| D-EVID-ID | where produced-value evidence ids live (report vs stamp) | in the stamp's evidence identifiers (A14), so `status` derives staleness |

## E. What this draft does not decide

- It does not close the editorial/substantive crack (study-graph §5/§10): the graph computes the
  blast radius; the human classifies. Anchors make the radius stable, not the judgment mechanical.
- It does not require declarations on legacy material (migration §8): parsing works without them.
- It does not make computed evidence mandatory for descriptive units (standing constraint).
- It does not pick the anchor syntax before the reader stack is verified (D-ANCHOR, M0).
