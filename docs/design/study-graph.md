# The study graph — the ontology and graph model

> **Superseded as current truth by [azvedi.md](azvedi.md).** Kept as research and rationale; where it disagrees with azvedi.md, azvedi.md wins.

Status: **design analysis, draft for the owner.** Nothing here is implemented (the repository still holds no
mechanics). This document fixes the *technical model*: what the nodes and relations of the graph over study and
preparation material are, where each is read from, what the built artifact looks like, and what the project uses it
for — the reading path, the author plan, and verification.

Two parts are **deliberately left unfinished** and recorded as open design tasks (§9): how a concept is declared
inside a file so a build can find it (its identity, synonyms, domain membership), and how computed material — a
formula, a number, a chart — joins the graph in order to *check* the prose instead of being described by it. Both
plug into the model below; neither changes it.

Read with [initial-design.md](initial-design.md) (§2 core ideas, §4 the package/project boundary, §6 plans) and the
[project review of 2026-12-06](../review/2026-12-06-project-review.md), whose tasks A2–A7 already assume a
prerequisite graph exists and ask for its rules. Those tasks stay open; this document supplies the object they
operate on, not their answers.

## 1. The hole

The design assumes this graph in three places and never produces it.

- **Plans (§6).** The inputs are "the tree (themes → sections → subtopics, prerequisites)" and "a chosen route". A
  folder tree states grouping, not order; a prerequisite is named in an article as prose; the route list is
  project-side text (§4). So the two load-bearing plan inputs are unverified and unchecked for drift. The review is
  exact: *plan quality = prerequisite-graph quality + effort estimates*, and the design "does not say how the graph
  is maintained as material grows".
- **Review (§2, prepare → check → stamp).** A reviewer is asked to find a lost condition, an unsupported claim, a
  distorted scope. Nothing enumerates what the article claims, so coverage equals the reviewer's attention.
- **Change impact (§2, editorial vs substantive).** The rule reads "recheck a change to a definition boundary,
  assumption, sign, unit, worked answer, or conditions of an observation, **plus its dependants**". "Dependants" is
  defined nowhere in the design.

One object answers all three: a typed graph over the corpus whose ordering half feeds the planner and whose
claim → evidence half feeds the reviewer. It is a **constraint on the path, not its author** — order and dates stay
code's job over a graph a human owns (§6, "plans are produced by code only"). Were the graph itself model-written,
"an LLM never chooses the order" would be false through the back door.

## 2. What the reference corpus already states (as measured)

Every number below comes from a plain read of the reference corpus under this design's §0; the extraction rules are
stated so the measurement is re-runnable, and they are the same rules the builder will implement.

| Signal | Form it exists in | Count |
| --- | --- | --- |
| themes / markdown files | top-level topic folders | 16 / 693 |
| written articles | a `**Статус:**` label in the body | 257 (all `черновик`; **0** carry a verified mark) |
| an outcome per article | a `> Зачем спрашивают…` blockquote as the first block | 294 |
| **prerequisites** | **three different labels for one role**: `**Prerequisites:**` (36 `options`, 9 `math`), `**Пререквизиты:**` (43, the other themes), `**Перед разделом:**` (59, at section level); each a prose paragraph carrying relative links | **88 articles** declare them, the two subtopic labels being **disjoint** (0 overlap); 273 links from the English-labelled set alone |
| a reverse pointer | `**После:**` | 5 |
| a term imported from elsewhere | `Определения терминов: [02.01](…)` — the one prerequisite-shaped line an existing tool validates | 29 |
| terms defined in the article | a `## Термины` section, `- **term** [перевод] — определение`, later uses in italics | 127 files, 632 definitions |
| a term vocabulary with synonyms | `<theme>/GLOSSARY.md`, table `Термин (EN) \| Русский \| Определение`, the definition pointing at subtopic numbers | exists in **1 of 16** themes, 133 term rows; `AGENTS.md` rules the other themes to keep none |
| evidence for what the article asserts | a `## Как проверено` section: which module, which hand recomputation, which tolerance | 61 |
| the limits of that evidence | a `Границы проверки` bullet inside it | 14 |
| how to re-run the evidence | a `## Как запускать` block with the command | 194 |
| what kind of evidence a figure is | prose labels on the claim: `сценарий` / `прокси` / `реальные данные` | 92 / 4 |
| source keys | `scheme:identifier` in a code span or link label (`doi`, `arxiv`, `ssrn`, `git`, `web`, `lib`, `wiki`) | 475 unique keys over 82 files, 0 malformed |
| the role of a source | bolded labels in `## Статьи и материалы`: *С чего начать* / *Первоисточник* / *Углубление* | 35 files carry the section |
| computed companions | relative links to `*.py`, `charts.py`, `charts/*.html`, PNG previews named `<page>_<i>.png` from the generator | present; no field names them |
| a claim register | `docs/reviews/claims/<theme>__<section>__<subtopic>.md`, rows per review round | 2 files — started, not adopted |
| **all relative links, broken** | every `[text](path)` outside URLs | **5255, of which 0 broken** (14 breaks in the corpus are all `file:line` citations inside review reports) |
| the declared prerequisite subgraph | 273 edges over 110 articles | **0 cycles, 1 connected component**, 38 % of edges cross a theme boundary |
| reading routes | `docs/routes/README.md`, tables per role with a `Пререквизит` column | 22 rows, 19 linked, 3 naming material that does not exist yet |
| an order already derived by code | a topological sort over `a раньше b` edges harvested from route bodies (`_prep/roadmap.py`) | running today; on a cycle it **clears the chosen node's predecessors silently** |

Four readings of this table decide the design:

1. **The corpus already states the ordering edges; nothing reads them.** 88 written articles carry an authored
   prerequisite statement whose links resolve 100 %. The graph's first job is parsing, not invention.
2. **The failure modes are coverage and label drift, never precision.** 88 of 257 written articles (≈ 34 %) declare
   prerequisites, and they do so under **two labels no rule unifies** — a builder keyed to one would silently lose
   the other 43. Meanwhile links essentially never break. So the report leads with *how much of the corpus is wired,
   and under how many names*, and the planner must work at 34 % coverage, not wait for 100 %.
3. **The route is already derived from the graph by hand, and the project says so.** `docs/routes/README.md` states
   that reading order comes from subtopic prerequisites and the role's task — not from folder numbers — and settles
   disagreement between route and graph by hand, one file at a time; the reader then topo-sorts the result. That
   chain is exactly what the builder should own. Its present cycle policy — drop the predecessors and keep going —
   is the one behaviour this design must not inherit: A6 fixes cycles as *reported, human-resolved*.
4. **Unwritten material is already in the corpus, addressed and prerequisite-bound before it exists.** A route or
   plan step names `math 10.01–10.03` as plain text, "README появится с написанием раздела", and the roadmap carries
   such steps as `exists: false` rather than as errors. A `gap` node formalises what the reader already models; the
   author plan then inherits an *address*, not just a name.

## 3. The model

| Layer | What it is | Owner | Where it lives |
| --- | --- | --- | --- |
| **Ontology** | which node kinds exist, which relations may join which kinds, which origins a relation accepts | the package (method), versioned | `src/azvedi/graph/`, one `tomllib`-read registry |
| **Vocabulary** | the concepts and synonyms the material speaks about | the project (topic) | the project — **form undesigned, §9.1** |
| **Graph instance** | nodes and typed edges, each carrying where it was read and how it was obtained | edited by nobody: it is built | the project, `.azvedi/graph/{nodes,edges}.jsonl` + `report.json` |
| **Uses** | plan order, author plan, review coverage, connectivity checks, reader navigation | the package (code) | `plan/`, `checks/`, `review/`, `reader/` |

Five rules hold it together. Each closes a failure the project exists to prevent.

1. **Derived, never hand-edited.** A human writes the ontology, the vocabulary, and the declarations inside
   articles; edges are what the build read. A hand-edited graph is a second truth about the material and always
   loses the race against it.
2. **Nothing a model invented is ever a key.** A node id comes from a path, a registry entry, or a fact printed in
   the source — a `doi:` key, a heading, a file name. A model may *propose* a name; it stays a proposal until a
   human admits it to the vocabulary. A made-up id in a key turns one typo into a permanent phantom no check can
   later distinguish from a real node.
3. **Every edge carries its support** — where it was read, and how. An edge with no support is not stored. An edge
   is a claim about the material and is held to the rule the material is held to.
4. **A gap stays a gap.** A reference that resolves to nothing is kept as a `gap` node with its surface text and its
   mention count: never dropped, never guessed into an entity. A dropped reference is the costliest defect
   available, because the material then reads as complete.
5. **Ordering power is human-only.** A model-read edge may describe, never order. Hard ordering edges (§3.2) accept
   `author` origin alone — otherwise the plan's order is model output wearing a graph's clothes.

**Two scales, one graph.** A document's graph is not a separate graph: it is the part of the corpus graph whose
*scope* is that document. `requires` reads across scopes, review coverage reads inside one. Same kinds, same
relations, same artifact.

### 3.1 Node kinds

`id_from` is rule 2 made concrete; the last column is what §2 measured, so a kind with no form today is marked as
needing §9.1 or §9.2 rather than quietly assuming one.

| Kind | What it is | `id_from` | In the corpus today |
| --- | --- | --- | --- |
| `unit` | one study unit: article, outcome, status, revision | the dotted address the material itself uses (`02.03`), which existing code already resolves from text to a folder; the path is where it lives, not what it is called | yes — address in every H1 and folder name, resolver in the reader |
| `section` / `theme` | grouping, and the rules map | path / rules key | yes — and a machine-read theme→rules map table already exists |
| `outcome` | one observable thing the learner can explain, calculate, diagnose or decide | **§9.1** | the `> Зачем спрашивают…` block on 294 articles states it in prose; no id |
| `term` | a concept the material defines and uses | **§9.1** | `## Термины` (127 files, 632 definitions, EN name + Russian equivalents in brackets) and one theme glossary (133 rows) — no stable ids; 15 themes have no vocabulary by rule |
| `rule` | a formula or scoped statement with its conditions | **§9.1 / §9.2** | **no id form at all** inside articles — no `{#id}`, no `<a id>`, no numbering; the anchor machinery covers the *rules layer* (`_rules/*.md`, method texts), and a formula is referenced by its heading or by prose |
| `claim` | one key claim of one unit, at a locator | unit + locator | nearest forms: the `## Как проверено` bullets (61), the `Границы проверки` limits (14), and a started claim register (`docs/reviews/claims/`, 2 files keyed by folder) — all prose, no address |
| `source` | an external source a key names | `scheme:identifier` | yes — `doi:` / `arxiv:` / `ssrn:` code spans, with a role word nearby |
| `artifact` | a companion of a unit: solution, module, data, chart | its path | yes — relative links to `*.py`, `charts.py`, `<theme>/_data/…` |
| `value` | a computed quantity the article publishes: a number, a chart's series | **§9.2** | stated inline with tolerances; nothing binds a stated number to the code that yields it |
| `gap` | something the material names that has no node | the normalised surface text | new: rule 4; the route's plain-text steps are gaps today, uncheckable |

`claim` is the kind that pays for the graph in review. Today "key claim" is a unit of prose attention; as a node it
has support edges, so an article's verification state becomes countable — claims with support, with one line of
support, with none — and the optional claim register of §2.5 stops being a separate file to keep in sync: it is a
projection of the graph.

### 3.2 Relation kinds

`orders` is the only column the planner is obliged to respect.

| Relation | From → to | Orders? | Origins | Read from |
| --- | --- | --- | --- | --- |
| `requires` | unit → unit | **hard** | author only | the article's prerequisite block; a `gap` end is legal and is blocking |
| `uses` | unit → term, rule | soft: a used term must be defined at or before | author, source, inferred | where a term occurs in the article |
| `defines` | unit → term, rule | no | author, source | the article's term section, the glossary pointer |
| `states` | unit → claim | no | author, source | the article's structure |
| `supported_by` | claim → source, artifact, claim | no | author, source, inferred (quote required) | the locator next to the claim; the `Как проверено` bullets |
| `computed_by` | value → artifact | no | source | which module or generator produces the stated number (§9.2) |
| `assesses` | artifact → outcome | no | author, source | the self-check and its expected answer |
| `variant_of` | rule ↔ rule, unit ↔ unit | no | author | two accounts of one rule under different conditions or conventions |
| `leads_to` | unit → unit | **soft** | author, source | a section index, "see also" — §2: "ordinary links are navigation" |
| `duplicate_of` | unit → unit | no | inferred, never applied | proposed by a check, decided by a human |

Hard versus soft is the cycle policy the review asked for (A6) written into the schema: only `requires` must be
acyclic; `leads_to` may cycle and the planner ignores it when ordering. Measured on the reference corpus, the
declared prerequisite subgraph has no cycle today — that is a fact about 273 edges, not a property of the method,
and detection still runs at every build. A mutual prerequisite that is real (a co-requisite) needs its own kind or
a declared exemption; still open with A6.

Three kinds are absent, and their absence is a decision. **A navigation link is not an order edge**: a link states
that one text points at another, not that one must be read first, and reading the 5255 corpus links as
prerequisites would invent a curriculum nobody wrote. **Similarity is not a relation**: an embedding neighbour says
two texts look alike, not that one follows from the other. **There is no `related` catch-all**: a relation with no
semantics cannot be checked, and an unchecked relation type is where a graph starts lying.

### 3.3 Origin classes

| Origin | Meaning | Consequence |
| --- | --- | --- |
| `author` | a human, or an authoring agent acting on a human's brief, wrote it in a structured place the human owns | strongest; the only origin that may order |
| `source` | a deterministic parser read it out of the text or a file — a link, a heading, a `doi:` key, a companion file | no model call, no token, re-runnable in CI |
| `inferred` | a model read it in prose | kept only with a verbatim quote that occurs in the source; the quote is checked mechanically, not believed |

Two readings of the same relation, endpoints, applicability and version are **one edge with two supports**, the stronger origin
winning. Two places stating one relation is corroboration; two edges would make a duplicated statement look like two
independent ones — the error the evidence rules already close for sources ("retellings of the same underlying
evidence count as one line of support", §2.4).

### 3.4 A worked fragment (illustrative; no topic is being taught)

```text
{"node":{"id":"unit/options/02.03","type":"unit","scope":"options","label":"…"}}
{"node":{"id":"unit/math/05.03","type":"unit","scope":"math","label":"…"}}
{"node":{"id":"gap/term/theta","type":"gap","label":"theta"}}
{"edge":{"rel":"requires","src":"unit/options/02.03","dst":"unit/math/05.03","origin":"author",
         "supports":[{"where":"unit/options/02.03#prerequisites","scope":"options"}]}}
{"edge":{"rel":"supported_by","src":"claim/options/02.03#c4","dst":"source/doi:10.1080/13504869600000015",
         "origin":"source","supports":[{"where":"unit/options/02.03#sources","scope":"options"}]}}
{"edge":{"rel":"uses","src":"unit/options/02.03","dst":"gap/term/theta","origin":"source",
         "supports":[{"where":"unit/options/02.03#terms","evidence":"theta","scope":"options"}]}}
```

The last line is the schema's point: the article leans on a term nothing defines, the build records the demand as a
named gap instead of inventing a node, and that one gap is at once a broken reading path and an authoring backlog
item. §7 and §6 consume it; nothing repairs it silently.

## 4. The build, and what makes it trustworthy

**Inputs:** the tree, the articles, vocabulary, rules and marker maps, the ontology and source identities used by extraction. **Outputs:** sorted
`nodes.jsonl` / `edges.jsonl` and `report.json`. Nothing else is written — the build never edits the corpus.

- **Byte-stable.** Same input → identical bytes: sorted by node id and by edge key, keys sorted inside each line, no
  timestamps inside the artifact (build metadata goes to the report), atomic writes, and an unchanged rebuild
  touching no file. The diff of this artifact is the only cheap review surface for *relations*; a build that churns
  buries a real change under noise.
- **Validated against the ontology, rejections counted.** Unknown kind or relation, disallowed origin, wrong
  endpoint kinds, an edge without a support, an inferred edge without a quote — each rejected with a reason and
  tallied in the report, so a dropped record stays visible as a number instead of vanishing.
- **Bound to its extraction inputs.** The report carries their fingerprint, including schema and builder semantics.
  `verify` compares the current inputs and reports a stale graph. Like every recurring check here, it **offers and never writes**: it prints what to
  rebuild.
- **Deterministic where the corpus is explicit, optional where it is not.** §2 shows the whole ordering layer is
  already `source` origin: links, paths, source keys, term sections, companion files, route tables. A model's role
  is only to *propose* (§3.3), and proposing is optional in v1. Two build rules protect that layer, both cheap:
  prose scanners skip code, while the source-key parser can read code spans in declared source locations. A name resolves by fixed levels — id, then title, then file name —
  where a name claimed twice at one level resolves to neither, and a later level never overrides an earlier one.
- **Where the code goes:** `src/azvedi/graph/`, in the stdlib-only core next to `plan/` and `checks/`, so `check`,
  `verify`, `status` and `plan` run before any extra is installed (§3). The vocabulary and the built graph are
  **project state**: the package ships neither state nor topic (§4).

**Scale, and what it rules out.** §2 measures the reference corpus at 693 files, 257 articles, 273 ordering edges,
and the whole graph at a few thousand nodes and tens of thousands of edges. Dictionary adjacency with iterative
BFS/DFS, Tarjan's SCC written iteratively (a prerequisite ladder is exactly the shape that overruns Python's
recursion limit), and union-find components are all linear and all stdlib, so `graph/` needs no dependency. This is
also why the design takes no graph database, no query language, no server and no approximate subgraph solver: at
this size exact traversal is fast enough to run on every save, it is explainable to a learner, and its tie-breaks do
not vary between runs — which is what A5's reproducible order depends on.

## 5. The graph inside one document, and its lifecycle

The hypothesis in the brief holds, and it is the stronger half of the design: **a single document needs the graph
before the corpus does**, because inside one file the graph *is* the rubric made checkable. The rubric (§2, "What a
study article must deliver") demands five kinds of material — outcome, definitions with their limits, a
representative example, a self-check with an expected answer, evidence for key claims. Each demand is an existence
question about a node or an edge. Today each is verified by a reviewer noticing it; §2 shows the corpus already
carries the same five as *labelled sections* — an outcome on 294 articles, terms on 127, a verification section on
61, stated limits of that verification on 14 — which means the document graph is mostly a parsing problem, not a
writing problem.

| Stage | What enters the graph | What the graph gives back |
| --- | --- | --- |
| **Draft** (brief, skeleton) | the outcome, the terms the unit will define, the claims it means to make, the evidence planned, the prerequisites | a checklist instead of an intention: planned nodes with no text yet are visible gaps, so an economical draft that loses a condition loses it in the open rather than in prose |
| **Realise** (write the article) | `defines` and `uses` for terms, `states` with a locator for claims, `supported_by` for evidence, `computed_by` for numbers and charts | the draft is finished when every planned claim has a locator and a support; the diff of a draft reads as a diff of claims, not of paragraphs |
| **Check** (mechanical) | — | dangling prerequisite, term used and never defined, claim without support, source key not resolving, companion unreferenced (§7) |
| **Review** (independent) | the reviewer's verdict per claim | coverage: which claims have no support, or exactly one line of it; each report row attaches to a node, so a finding has an address |
| **Stamp** | the accepted revision's node set | the stamp's scope becomes a node set, and "plus its dependants" (§2) becomes a computation: which claims, units and conclusions hang off what changed |

The last row is the honest statement of what the graph does for the design's weakest joint. The review calls the
editorial/substantive split "the main crack in a status you can't lie to", because classification stays a judgment.
The graph does not close that crack — whether a reworded sentence still asserts the same claim is a human call. What
it removes is the blindness: the blast radius is computed and shown *before* the human classifies, so the judgment
is made about a named set of dependants instead of about a diff of prose.

## 6. What the project uses it for

| Purpose | Edges it reads | What changes against today's design |
| --- | --- | --- |
| **Study plan** (§6) | `requires`, `outcome` | A route orders the closure of the selected outcomes under the active hard prerequisites. Show missing dependencies and unknown coverage separately. Draft material carries a status label under ordinary study. |
| **Preparation by date** | `requires`, `outcome`, `assesses` | A2's feasibility test runs over the closure; a downward-closed cut is exactly "no dropped node keeps a dependant"; the uncovered banner names lost **outcomes**, not lost files. |
| **Revision** | `variant_of`, `requires` | the ladder stays per unit and per state (§6: it does not learn). The graph contributes a *report*, not a scheduler change: a `variant_of` pair revised apart is how a learner ends up quoting the wrong convention; a neighbour of a revised unit that is itself overdue is worth surfacing in the same sitting. |
| **Author plan** | `gap`, `requires` | "what is still unwritten" stops being a hand-kept file: gaps ranked by how many units depend on them, then by transitive dependants. §2 already found the corpus doing this by hand and by convention. |
| **Routes** | `requires`, `outcome` | Generate routes from learner-selected outcomes, active conditions and authored dependencies. Role-specific preferences guide choices among eligible units. |
| **Verification / review** | `states`, `supported_by`, `uses`, `defines`, `computed_by` | per-claim coverage for the reviewer; findings with an address; the change-impact set for triage. |
| **Reader** | everything, scoped to the open unit | prerequisite breadcrumb and backlinks from the same artifact the plan reads, so the two cannot disagree. |
| **Contract integrity** (`check`, `verify`) | all | relation integrity joins the checks for links, terms, anchors and keys; graph staleness joins `verify`. |

## 7. Connectivity: what must be true, and the checks

A study graph can be perfectly connected and give a useless path, and can have lonely nodes and be fine. The
property is not "connected". It is these four, in order:

1. **Closed** — every hard prerequisite of every unit in a route is itself in the route.
2. **Grounded** — the route has entries: units reachable with no unsatisfied hard prerequisite.
3. **Well-formed** — active hard prerequisites are acyclic for the selected route, and each endpoint exists or is a `gap`.
4. **Self-explaining** — whatever a unit `uses`, it or an earlier unit in the order `defines`.

Check 4 is the one no general-purpose graph tool offers and the one that catches the defect class this project
exists for: an article that uses a term it never introduced, or defines it three units later. It is not even a graph
property — it is a property of the graph *against the plan's order*, which is why the graph and the planner are
checked together at every build and not once at extraction. Graph drift is the normal regime.

| Check | Catches | Where it runs | Severity |
| --- | --- | --- | --- |
| unknown kind / relation / origin, wrong endpoint kinds | schema drift | build | rejected, counted |
| `requires` cycle | a plan that cannot be ordered | build, `check`, `verify`, every plan build | blocking for the plan |
| dangling `requires` (a `gap` end) | an unwritten prerequisite | same | blocking for that unit's place in a route |
| unreachable unit | material no route ever visits | `check`, plan build | warning; blocking for the route that should hold it |
| no entry in a theme | a route with no first week | plan build | blocking |
| more than one component in a route | "one route" that is really two | plan build | warning |
| term used, never defined | the lost-condition defect | `check`, review brief | blocking for a stamp |
| term defined after use | an order the path violates | plan build | warning |
| claim without `supported_by` | an assertion the reviewer cannot check | review | blocking for a stamp |
| outcome no unit delivers; unit no self-check assesses | a hole, or a dangling rubric row | `check` | warning |
| degree-0 unit | only the folder tree knows it exists | `check` | warning |
| **coverage**: share of articles declaring prerequisites, of claims with support, of terms in a vocabulary | how much of the corpus is wired at all (§2: 88 of 257 articles / 61 verification blocks / 1 of 16 themes with a vocabulary) | report, `check` | report, with a target set by the owner |
| hub list (top in-degree) | a "prerequisite" that is really a missing root section; a node whose removal splits a route | report | report |
| longest chain; dependants per unit | a ladder longer than the weeks allow; which gaps hurt most | report | report |
| share of `inferred` edges | how much of the graph nobody actually stated | report | report |

The hub check is not hypothetical. In the reference corpus the single most-required article is a theme *glossary*
(required by 18 units): authors used a reference list as a prerequisite because nothing else expressed "read the
vocabulary first". That is a missing `section` root wearing a hard edge, and the report is what surfaces it.

No threshold is invented here either: the first real build produces §2's numbers as its own baseline, and the values
that gate a decision (D-CONNECT-GATE) come from the owner after that, not from this document.

## 8. Migration: the model has to be useful before any file is edited

Adding a declaration to a stamped article changes its digest, and the migration principle forbids touching the
fingerprint of already-stamped material. That fixes the order of work:

1. Build from what §2 measured as already present — prerequisite blocks, links, term sections, `scheme:identifier`
   keys, companion files, route tables — with **no article edits, no tokens, no fingerprint moves**, and measure it.
2. The gap-derived author plan, the connectivity report and the route projection are already worth having here.
3. New declarations arrive when material is written or intentionally re-reviewed, **never as a bulk pass**.
4. Until a unit declares its prerequisites, show prerequisite coverage as unknown. Tree order and `leads_to` help
   browse. Preserve role goals and applicable conditions as human-owned inputs to closure. It must be useful at the measured coverage of §2 (about a third of
   written articles, split across two labels), because that is the coverage it will meet — and the label split is
   why a builder must read a *set* of markers per role, not one string.

This is also why §9.1 is design work rather than an implementation detail: the declaration form is the one thing in
here that eventually touches every existing file, so it must be right before it is used and pilot-tested (M0) before
it is required.

## 9. Not designed here (open design tasks)

### 9.1 How concepts are declared in files, with synonyms and domains — **unfinished, A8**

The model needs concepts to be findable. The corpus has them in two uncoordinated places (§2: an in-article
`## Термины` list on 127 articles, one theme's `GLOSSARY.md` table on 133 term rows with an EN name, a Russian name and a
pointer to the subtopics that explain it) and in fifteen themes not at all, by rule. Nothing here depends on the
outcome except `id_from: vocabulary`. What that design must answer:

- **Finding a concept.** A build must locate a definition without inference, but every marker in this corpus is a
  prose label *in the learner's language* — and the same role is already spelled differently in different parts of
  one corpus: prerequisites live under `**Prerequisites:**` on 45 articles and `**Пререквизиты:**` on 43 disjoint
  others, plus `**Перед разделом:**` at section level. A parser keyed to one string loses half the layer silently,
  which is a worse failure than an error. So the first question is the marker itself: a contract-declared map of
  role → accepted marker names (D-MARKER-FORM), language-independent inline markers, or position in the template.
  Getting this wrong makes the parser language-specific, which violates §2.3 of the design.
- **Identity and synonyms.** Whether a term has an id of its own or borrows the anchor of its definition; the corpus
  already pairs a name with its translations in a fixed shape (`**term** [перевод]`) and marks every later use in
  italics, which is a recognition mechanism a build can reuse rather than invent; whether declaration is per-file,
  per-theme or global; and how a synonym is declared — alias sets matched exactly after normalisation, since a fuzzy
  rule that merges two terms differing by a letter also merges two different things, and a name claimed twice must
  resolve to neither and be reported rather than picked.
- **Domains.** Whether a concept belongs to one theme or may belong to several; whether a theme-scoped term shadows
  a global one; what happens when two themes define the same term under different conditions — the evidence rules
  already expect variants taught with their contexts, so this is where `variant_of` gets its domain answer. Note that
  38 % of declared prerequisite edges already cross theme boundaries, so a theme-only vocabulary would split the
  graph along a line the material does not respect.
- **Ownership and growth.** Who admits a term to the vocabulary, and how a model's proposal becomes accepted without
  ever becoming a key by itself (rule 2). The corpus has one precedent worth copying: an explicit import line
  (`Определения терминов: [02.01](…)`, 29 articles) is the only declarative relationship there that a tool actually
  validates, bad targets included.
- **Recognition.** How a term in running prose is recognised as the same term, given that guessing is forbidden —
  which is the honest reason §9.1 cannot be folded into the builder.
- **What is not order.** The corpus already carries labels of exactly this kind and rules them non-ordering:
  `Горизонт: … · Классы активов: …` is declared "метки подтем, а не папки … не задают порядок". Keep them as
  attributes or display facets, never as edges.

Why it is not answered here: it fixes the writing surface of every future article and changes existing fingerprints,
so it needs the M0 pilot and the owner's decision, not a proposal parked beside the model it serves.

### 9.2 Computed material as graph members that verify the text — **unfinished, A9**

A section of its own: formulas with their assumptions, numbers with their derivation, charts with their generator
and inputs — all as graph members whose job is to **check the prose instead of being described by it**. The corpus
already does this work by hand and already writes it down: the `## Как проверено` block (61 articles) states which
module with which asserts, which values were recomputed by hand, which tolerance was used, which published figures
were reproduced from a named source at a pinned revision, and — in 14 articles — a `Границы проверки` bullet naming
where the check stops; a `## Как запускать` block (194 articles) states the command; and each figure carries a prose
kind label (`сценарий` / `прокси` / `реальные данные`). That is the draft form of
`claim → supported_by → value → computed_by → artifact`. What remains to design:

- which numbers and formulas must be nodes at all (the design's "key claim" test decides, and needs a mechanical
  companion: a figure quoted in the article that no generator emits) — today a formula has **no address of any
  kind**, so this sub-design owns the addressing problem that §9.1 owns for terms;
- what "the same calculation" means across a regeneration — inputs, data snapshot, version, seed. The corpus already
  draws the line the graph should inherit: generator modules and `.csv` inputs sit **inside** the unit's fingerprint,
  generated `.html` and `.png` pages **outside** it, and preview files are named mechanically from their page
  (`<page>_<i>.png`). So "the code is content, the output is a derived artifact" is existing policy, not a new one;
- how a value stated in prose is matched against a produced one: exact, tolerance, or formatting (the corpus states
  tolerances as `10⁻²`-style text, and "допуск — последний знак таблицы" is a convention a checker cannot parse);
- the split the stdlib rule forces: **the edges are stdlib-checkable** (which generator, which data file, which
  value the article asserts, whether the generator is referenced at all), while **reproducing** the number needs the
  `[charts]` extra. A CI core run can therefore prove a claim is *wired* to a generator and only an extras run can
  prove the generator still emits that value — two results, reported separately, never merged into one green;
- the reverse edge, which is the actual prize: a chart or module that recomputes and no longer matches the article
  should reopen the specific claims that quote it, which is the design's existing rule ("a change to the supporting
  edition, data, or code can require this path even when the Markdown stays identical") made automatic in
  detection and human in decision.

### 9.3 Effort per unit — open with A4

Per-unit effort rides the same graph (a cut is closed over `requires`) but is a separate model: the unit of measure,
calibration, companions included, atomicity against the week. Unchanged here.

## 10. Non-goals

No topic content in the package; no model choosing order; no graph server, query language, or new core dependency; no
embedding-derived edges; no auto-repair of connectivity (a check proposes, a human decides — the ladder the review
already sets for cycles); no claim that the graph decides whether a change is editorial or substantive.

## 11. Open decisions (owner)

| Code | Question | Position of this analysis |
| --- | --- | --- |
| D-GRAPH-SCOPE | do companions and source copies join as nodes, or only articles? | include them (`artifact`, `source`): companions carry the evidence, and an edge to somewhere outside the graph cannot be checked |
| D-GRAPH-ONTOLOGY | relation kinds closed in the package, or project-extensible? | closed, with soft navigation kinds project-extensible; a project-invented *ordering* kind would bypass §3.3 |
| D-MARKER-FORM | how does a build find a structural block when its heading is in the learner's language? | a contract-declared map of role → **set** of accepted markers, shipped with package defaults for the template (§9.1); measured proof this matters: one corpus states prerequisites under two disjoint labels plus a third at section level. Inline machine markers only where a role has no natural prose |
| D-PREREQ-FORM | where a unit's prerequisites are written, and inside the reviewed digest? | in the article, where the corpus already writes them (§2) — the task is to pin the grammar of an existing block, not to invent a field. Note the precedent that the status line is deliberately excluded from the fingerprint while reviewed prose is not: an edge a reviewer must see cannot live in excluded metadata |
| D-CLAIMS | does the optional claim register become a projection of the graph? | yes, if `claim` nodes work; the register should not first be built as its own file |
| D-GRAPH-STATE | is the built artifact committed in the project? | yes — the edge diff is the review surface for relations |
| D-GAP-UNITS | does a gap become an author-plan item automatically? | yes, ranked by dependants; it stays a proposal until the owner accepts a unit |
| D-ORDER-FROM-LINKS | may the plan ever order units from links? | not for dates; `leads_to` may order display only, marked weak (§3.2) |
| D-ROUTE-SOURCE | is the route file generated, reviewed by hand, or hand-written? | generated from the closure and committed; the corpus's current arrangement (§2) maintains agreement by hand and states which file wins when they differ |
| D-CONNECT-GATE | the threshold values in the connectivity report | after the first real build (§7), by the owner |
