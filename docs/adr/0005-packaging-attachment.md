# ADR 0005 — Packaging and attachment

> **Status: accepted.** Design: [azvedi.md](../design/azvedi.md) §3, §14. Blocks are accepted commitments; open questions stay in the design.

azvedi borrows only akmon's attachment model — carrier, mount modes, a record file, `init`/`sync`/`verify`/`update`,
a core without dependencies — and is neither part of akmon nor its plugin. These seven codes were carried over from
the superseded [initial-design](../design/initial-design.md) (§3, §5), whose options and recommendations came from the
package design of the reference project (`exam_preparing`); each is accepted on its recommended option.

<a id="d01"></a>
### D01 — Stdlib-only core

Decision-ID: DEC-0005/D01 · Code: D-CORE-STDLIB

- **Scope:** the dependencies of the core packages (`contract`, `status`, `review`, `sources`, `checks`, `graph`,
  `plan`, `similarity`, `metrics`, `attach`).
- **Premises:** `check`, `status`, `verify` and `sync` must run in CI and pre-commit before any extra is installed
  (design §3); the core needs no more than `tomllib`.
- **Choice:** the core imports only the standard library. External programs it calls (`git`, review engines) are
  runtime requirements declared in the contract, never imports.
- **Alternatives rejected:** free use of dependencies in the core — the gating commands would need the full install
  before they can run.
- **Consequences:** embeddings stay out of the core (ADR [0003 D03](0003-graph-similarity-plans.md#d03)); a test
  asserts that the core imports nothing outside the standard library.
- **Reconsider if:** a core function cannot be met by the standard library at an acceptable cost.
- **Links:** design §3; spec [R1, R13.2](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — Charts and reader are extras

Decision-ID: DEC-0005/D02 · Code: D-EXTRAS

- **Scope:** the packaging of the chart machinery and the reader.
- **Premises:** charts need `plotly`, `numpy`, `kaleido`; the reader needs a web stack (design §3, AGENTS.md); the core
  is stdlib-only (D01).
- **Choice:** `azvedi[charts]` and `azvedi[reader]` are optional extras; the core never imports them.
- **Alternatives rejected:** charts and reader in the core — would break the stdlib-only core and the CI path of D01.
- **Consequences:** logic the core needs (revision ladder, route ordering) lives in `plan/`, not in the reader;
  the console program adds `reader` and `charts` only when the extras are installed.
- **Reconsider if:** an extra's dependency becomes standard library, or the extras are dropped from the package.
- **Links:** design §3, §12; spec [R13.2](../specs/azvedi.spec.md).

<a id="d03"></a>
### D03 — Mount modes `package`, `path`, `vendored`

Decision-ID: DEC-0005/D03 · Code: D-MODES

- **Scope:** the ways a consumer can mount azvedi in v1.
- **Premises:** the permanent mount is a git-tag pin; the reference migrates through shims with a local path
  dependency before any release exists (design §15 step 3); an offline consumer needs a copy.
- **Choice:** `package` (git tag, permanent), `path` (local, during migration) and `vendored` (a copy, on demand).
  `submodule` and `subtree` are added when a consumer needs them.
- **Alternatives rejected:** `package` only — no migration path before releases and no offline mount; `submodule`/
  `subtree` now — no consumer asks for them.
- **Consequences:** `.azvedi.toml` records the mount mode; `sync` and `verify` behave the same in every mode.
- **Reconsider if:** a consumer requires `submodule` or `subtree`.
- **Links:** design §14, §15; spec [R19, R21.2](../specs/azvedi.spec.md).

<a id="d04"></a>
### D04 — A separate tool-written `.azvedi.toml`

Decision-ID: DEC-0005/D04 · Code: D-RECORD

- **Scope:** where the attachment record (version, mount mode, materialised files with hashes, digest generation)
  lives.
- **Premises:** `study.toml` is written by a human; the record is written only by the tool (design §5).
- **Choice:** a separate `.azvedi.toml`, written only by the tool.
- **Alternatives rejected:** a `[package]` table inside `study.toml` — mixes tool-written and human-written content in
  one file.
- **Consequences:** `sync --check` and `verify` compare against the record's hashes and write nothing; `init` writes
  `study.toml` only if absent, plus the record and materialised files; `sync` writes materialised files, the managed
  import block, wrappers and the record; `update [--ref]` rewrites the record and materialised files, never
  `study.toml`, and prints pending contract migrations; `migrate` prints the contract migration diff and only
  `migrate --apply` writes `study.toml`; CI runs `azvedi sync && azvedi sync --check`.
- **Reconsider if:** consumers find two files at the root a real cost and a merged file can keep the writers apart.
- **Links:** design §5, §14; spec [R1.4, R19](../specs/azvedi.spec.md).

<a id="d05"></a>
### D05 — Method materialised into `_azvedi/method/` behind a managed block

Decision-ID: DEC-0005/D05 · Code: D-METHOD-DELIVERY · Replaced by [D12](#d12)

- **Scope:** how the English method texts reach the consumer's `AGENTS.md`, and whether the generated copy is
  committed.
- **Premises:** a committed import cannot point into a versioned virtual-environment path; a link into the package
  breaks in an environment with another version ([initial-design §3](../design/initial-design.md)).
- **Choice:** `sync` materialises the texts into `_azvedi/method/` and maintains a managed import block in `AGENTS.md`
  between `<!-- azvedi:imports -->` and `<!-- /azvedi:imports -->`. The generated copy is not committed; CI runs
  `azvedi sync --check`.
- **Alternatives rejected:** a copy pasted into `AGENTS.md` — package-owned and project-owned text in one
  file, so an update either overwrites hand edits or leaves a stale copy that nothing detects; a link to a
  path inside the installed package — breaks across versions; committing the copy — it is not a project document,
  and drift is caught by `sync --check`.
- **Consequences:** hand-written text outside the block is never touched; reading the method needs the package
  installed and synced.
- **Reconsider if:** the owner wants to read the method without the package installed.
- **Links:** design §14; spec [R19.1, R19.2](../specs/azvedi.spec.md).

<a id="d06"></a>
### D06 — One learner profile in v1

Decision-ID: DEC-0005/D06 · Code: D-PROFILES

- **Scope:** the learner profiles the contract may declare in v1.
- **Premises:** `unsystematic` (experience exists, theory has gaps) is the only profile described and checked by the
  reference's rules.
- **Choice:** one profile, `unsystematic`.
- **Alternatives rejected:** three profiles (novice / partial knowledge / refresher) — two of them have no described
  or tested rules behind them.
- **Consequences:** the contract's audience profile accepts one value; the method texts address one reader.
- **Reconsider if:** a consumer's learner fits another profile and its rules can be written and tested.
- **Links:** [initial-design §3](../design/initial-design.md) (minimal `study.toml`); spec: no dedicated requirement.

<a id="d07"></a>
### D07 — A consumer runs in its user's language; azvedi's own artifacts are English

Decision-ID: DEC-0005/D07 · Code: D-RULES-LANG

- **Scope:** the language of what a consuming project owns — its rule files (theme rules, the topic part of its
  `AGENTS.md`), review reports and study material — against the language of azvedi's own artifacts.
- **Premises:** the package's working texts are English, while material follows the contract's `[language].texts`
  (AGENTS.md § Language principle, design §4); the reference's rule files are English today; akmon's English-artifacts
  guardrail binds the development layer of a project, not the material it produces.
- **Choice:** a consuming project is run in its user's language: new rule files, the topic part of its `AGENTS.md`,
  its review reports and its study material follow that language; existing rule files are not mass-translated. Only
  azvedi's own artifacts — method texts, design, ADRs, spec, templates, tool docs, code comments — are English.
  akmon's English-artifacts guardrail governs the development of azvedi (and the dev layer of any project), not a
  consumer's study texts and rules.
- **Alternatives rejected:** keep all rule files English — contradicts the material-language choice for
  consumer-owned text; translate everything to `[language].texts` — a mass rewrite with no gain for existing rules.
- **Consequences:** the package's method texts stay English; the label catalogue is selected by `[language].texts`
  and catalogues are never mixed — a missing label in the selected catalogue fails `check`, and the shipped English
  catalogue is the catalogue of English material, not a fallback (§4); `check` parses no natural language in rule
  files (§4);
  grammar keys and enums stay ASCII while unit paths may use the user's script
  ([0008 D01](0008-identity-and-language.md#d01)).
- **Reconsider if:** mixed-language rule sets cause agents to miss or misread rules in a consumer.
- **Links:** design §4; spec [R2](../specs/azvedi.spec.md).

<a id="d08"></a>
### D08 — Skills have one source in `skills/`; a consumer gets stubs per provider

Decision-ID: DEC-0005/D08 · Code: D-SKILL-MODEL (owner directive)

- **Scope:** where azvedi's skills live and how a consuming project registers them.
- **Premises:** akmon solves the same task: the source stays in the root `skills/`, and each harness folder holds a generated
  stub, because a harness selects a skill by the frontmatter in its own folder.
- **Choice:** the same notation. The source of a skill is `skills/<name>/SKILL.md` in the root of this repository and ships in the
  wheel. `azvedi init` and `azvedi sync` write a stub for every declared provider: the source's frontmatter, a generated mark
  and a pointer to the source, found through `azvedi path`. `[attach].providers` names providers, not folders:
  `claude` is `.claude/skills`, `agents` is `.agents/skills`, `qwen` is `.qwen/skills`; default `claude` and `agents`.
- **Alternatives rejected:** a full copy of the skill in each provider's folder — several copies of one instruction, stale after each
  update of the package; a dependency on akmon for registration — a consumer of azvedi does not get akmon (design §1).
- **Consequences:** an update of the package changes what a skill says without a new `sync`, unless its frontmatter
  changed; `sync --check` reports that. Skills follow the commands that exist: `azvedi-library`, `azvedi-author`,
  `azvedi-review`; the others of design §14 come with their tools.
- **Reconsider if:** a provider cannot follow a pointer out of its folder.
- **Links:** design §14; spec [R36](../specs/azvedi.spec.md).

<a id="d09"></a>
### D09 — A project's rules are split by reader, and what the method says is not repeated

Decision-ID: DEC-0005/D09 · Code: D-RULES-LAYERS, D-RULES-SELFCHECK, D-RULES-SEARCH, D-RULES-REST, D-RULES-COVERAGE

- **Scope:** how the rules of the method and of a project reach each reader. Extends [D05](#d05).
- **Premises:** `AGENTS.md` of the reference is 67 KB and repeats much of the method; every helper loads all of it, while the reviewer gets none of
  it. Codex loads only the first 32 KB, by the reference's report, and its quality and depth rules stand after that point.
- **Choice:** (a) in steps. First a table "project section → method section": repeats, differs, missing in the method, project only; the owner
  decides each difference, and nothing is removed silently. Then repeats become links. The layers: everyone (prohibitions,
  confidentiality, language, a map of what to read for which work), the main session, the author, the worker, the reviewer. Separately and earlier:
  `[review].rules` lists the project's rule files that a review puts into the reviewer's copy.
  The differences decided so far. D-RULES-SELFCHECK (a): where an article is itself a task or a case, its self-check may point to the
  tests or the oral case instead of a task with `solution.md`; the method allows it. D-RULES-SEARCH (a): the worker level looks for sources
  and quotes them and returns everything it found; the main session judges support. D-RULES-REST (a): the stricter rule wins. From the
  method: proof that a mirror is the same text, `check --run`, a new worker after a rejection, a decision on
  every finding, a translation as a work of its own, a declared run for each computed number. Kept as the project's additions: the
  understanding questions, the format of a term, the depth of its explanation, basics explained in place. (Consent to each download was
  dropped by [0002 D10](0002-evidence.md#d10).)
  D-RULES-COVERAGE (a): an article starts from theses written from memory, each with the source that probably holds it; then the sources are
  opened, the theses corrected and extended and examples chosen; the text comes last. Starting from the sources was rejected, because
  the topic narrows to what was found; so was a full draft from memory, because the text is written twice and an unchecked
  phrase slips through. A source named from memory is a lead, not a citation. To be reconsidered if articles come out poorer.
- **Alternatives rejected:** only moving the important sections into the first 32 KB — the repeats and the cost at every start stay.
- **Consequences:** a general rule that only the project has moves into the method. The rules of the reference's old review tool stay
  while the tool is in use, and links to moved headings are checked by the project's own scripts.
- **Reconsider if:** articles written under the split rules break project rules more often than before.
- **Links:** design §14; spec [R19, R36](../specs/azvedi.spec.md).

<a id="d10"></a>
### D10 — A project rule may make its breach a major finding

Decision-ID: DEC-0005/D10 · Code: D-RULES-SEVERITY

- **Scope:** the severity of a breach of a rule from `[review].rules`. Extends [D09](#d09).
- **Premises:** by [0001 D10](0001-trust-loop.md#d10) a finding is `major` when a reader who trusts the text errs. A table copied from a book, or
  a colleague's name in the text, misleads no reader, so its breach would be `minor`, though the reference's rules call it major.
- **Choice:** (a) a rule may carry the mark `[major]`; its breach is then `major`. A rule without the mark keeps the severities of the method, and
  no mark makes a breach `blocking`.
- **Alternatives rejected:** no mark — a breach of rights could pass as a trifle.
- **Consequences:** the project answers for the number of marks: each one can hold a stamp back.
- **Reconsider if:** reviews stop ending because of marked rules.
- **Links:** spec [R45](../specs/azvedi.spec.md); [method/review.md](../../src/azvedi/method/review.md).

<a id="d11"></a>
### D11 — What a good article holds is a page of the method

Decision-ID: DEC-0005/D11 · Code: D-METHOD-CONTENT, D-CONTENT-TEXT

- **Scope:** the general rules of content that only the reference's `AGENTS.md` held. Carries out a consequence of [D09](#d09).
- **Premises:** rules such as a worked number before the formula, the authority of a source or alternatives to a single source hold in any
  project. In the reference they stood twice, for the author and in the extract for the reviewer.
- **Choice:** (a) `method/content.md`, read by the author and given to the reviewer after the review method; a breach is `minor` unless a reader errs. A
  project keeps what is its own: its reader, rights, confidentiality, the format of terms, its themes.
- **Alternatives rejected:** the page for the author only — a breach would pass the review unseen.
- **Consequences:** the prompt grows by about 4 KB. A general rule is now changed in azvedi, not in the project.
- **Reconsider if:** reviews fill with minor findings from this page.
- **Links:** spec [R50](../specs/azvedi.spec.md); [method/content.md](../../src/azvedi/method/content.md).

<a id="d12"></a>
### D12 — `AGENTS.md` gets a short managed block that says what to open; the method stays in the package

Decision-ID: DEC-0005/D12 · Code: D-AGENTS-BLOCK (owner: the delivery follows akmon's model) · Replaces [D05](#d05)

- **Scope:** how the rules split by reader ([D09](#d09)) reach a consuming project. The reference was split by hand; `init` and `sync` do not touch
  `AGENTS.md`.
- **Premises:** D05 imports the whole method into every session, which is what the split removed. akmon copies into a project only what has to be loaded at every
  start and finds the rest through `akmon path`; nothing of azvedi has to be loaded at every start but the table of what to open.
- **Choice:** (a) akmon's verbs and record with less copied:
  - `init` writes `study.toml` when absent, creates `AGENTS.md` with the block or appends the block to an existing one, and writes the record. For the provider
    `claude` it writes a `CLAUDE.md` of one import line when there is none; an existing one is left alone.
  - `sync` keeps the block between `<!-- azvedi:begin -->` and `<!-- azvedi:end -->` equal to what the package and `study.toml` give: the
    command that prints the method's folder, and a table "work → what to open". Text outside the marks is never changed. No method text is copied.
  - `verify` writes nothing and reports a missing or changed block, a rule file that does not exist, and an agent entry file (`CLAUDE.md`) that does not
    lead to `AGENTS.md`.
  - `update` moves to another release, then runs `init`, `sync --check` and `verify`; it never commits.
  - The project names its own files per kind of work in `study.toml`, and `sync` puts them into the row:

    ```toml
    [attach.rules]
    every = ["_rules/README.md"]         # any work
    author = ["_rules/authoring.md"]     # beside content.md, author.md
    sources = ["_rules/sources.md"]      # finding and checking a source
    session = ["_rules/session.md"]      # directing agents, accepting; beside delegate.md, revise.md, questions.md
    ```

    The reviewer's files stay in `[review].rules`: the driver hands them over, the table does not list them.
- **Against akmon:** there `init` writes the block once, it is the project's own text afterwards, and `sync` rewrites only a marked region of imports in it. azvedi's block is
  such a region as a whole: it holds nothing of the project but the file names from `study.toml`. Its lines name files to open instead of importing them.
- **Alternatives rejected:** (b) D05 — the cost at every start, and not every harness follows an import; (c) skills only — an agent that starts no skill
  never learns of the rules.
- **Consequences:** an update of the package changes the method without a `sync`; the table changes with `sync`. An agent must open the files
  itself and needs to read the package's folder. An old `AGENTS.md` that repeats the method is not split by the tool: the owner decides on each difference (D09).
  The record of [D04](#d04) lists the block and the stubs, not copies of the method. `[attach].run` says how agents of the project call azvedi in a shell, and the
  block uses it. `sync` does not add a missing block, it names `init`; `sync --check` counts it as a difference. `update` is built with the first release.
- **Reconsider if:** agents work without opening the files of their row, or a harness cannot read outside the project.
- **Links:** design §14; spec [R19](../specs/azvedi.spec.md).
