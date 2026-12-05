# azvedi — initial design

Status: **design stage, draft for the owner's approval.** No study-engine mechanics is implemented: the repository
holds the licence, this document, the two derived files (§9) and the development preparation (§8) — an installable
empty `azvedi` skeleton and the akmon dev layer. Every capability below is labelled **exists** (works today in the reference project, see §0) or
**design-only**. Name: `azvedi` — repository, project and Python package (see §10). Licence: Apache-2.0.
Language of this document: English — the package's technical and working documents are English; the learner's
material is not (see §2.5).

## 0. Where the idea comes from

azvedi does not start from nothing. The method it ships was worked out, and runs today, inside a **reference project**
(interview preparation across several quant/engineering topics): a private repository with a large corpus of study
documents, a checker that turns a draft into a *verified* document, a reviewer that runs a second model of another
family with internet access, a source-key scheme, a reader with spaced revision. In that repository the method and the
subject matter are mixed in the same files. azvedi is the plan to separate them: the **method** becomes a package,
the **subject** stays in the project that uses it. "Exists" below always means "exists in the reference project, in
code not yet moved into this repository".

## 1. Pitch

**azvedi is a pluggable component — a Python development dependency — that helps one person build study material and
keep a personal learning track on one topic or several.** The topic itself is described by the consuming project (a
small contract file `study.toml` plus the project's agent-instructions file, e.g. `AGENTS.md`). Everything about *how*
to make material trustworthy and how to plan study comes from the package: authoring stages, evidence norms, a claim
register, independent review, a status bound to a content fingerprint, source keys and local copies, checks, and a
reader/plan display. From the topic description and the learner's progress it builds a **plan**: for learning, for
revision, or for preparation by a date (an interview, an exam).

**For whom:** a learner (often a working engineer whose practice is ahead of their theory) who builds notes with the
help of AI agents, or by hand, and wants to be able to trust them.

**The problem it addresses.**
- Notes and LLM-written material read well but are unchecked: a number typed from memory, a formula with a lost
  condition, a source that does not say what the text claims. Nothing in the text shows which parts were verified.
- There is no durable personal track: no plan that follows the material's real state (which topics are written,
  which are verified, which the learner has already read and when to repeat them).

## 2. Core ideas

1. **The topic is described by the project; the method comes from the package.** The package contains no topic: not
   one formula or interview question. A project says *what* it studies; azvedi says *how* it is built and verified.
2. **Three reader plans plus an author plan** (design-only, §6):
   - *study* — what to read in which order, with a pace;
   - *revision* — what to repeat now, from the reader's state and an interval ladder;
   - *preparation by a date* — built backwards from a deadline: coverage, then oral answers, then a last week of
     revision;
   - *author plan* — what is still unwritten (exists today as a hand-kept plan file; rebuilding it from the tree is
     design-only).
3. **Material language is the learner's choice.** `study.toml` sets `[language].texts`; study material, plans, agent
   replies to the learner and the reader interface follow it. The package's own working documents (review prompts,
   reviewer checklist, agent and skill templates, method texts, tool documentation) are English and live only in
   the package; the project holds a generated, never hand-edited copy.
4. **Source → code → text chain.** An author may draft from memory, but nothing is accepted until it is verified
   against the content of an authoritative source (paper, textbook, official document, product documentation,
   pinned code). Every computed number in the text is printed by a module that reproduces it; every chart comes from
   the same functions. Blogs, social posts, forum answers, videos and AI-generated text are idea sources, never
   evidence. (**exists** as rules and tooling.)
5. **Staged authoring with a claim register and independent verification** (design-only; a draft process under
   a pilot): skeleton → sources → text → automatic checks → cross-check → review → verified (flow below). Each stage
   has an owner kind, an entry, an exit criterion and a return path. One *load-bearing claim* — the thing a conclusion
   or number stands on — is one register record: the claim with its conditions, its type, its source with place and
   version, and an outcome set only by a checker, never by the author.
6. **Status `draft` / `verified` bound to a content fingerprint** (**exists**). A document is a draft until a review
   from an independent engine has been triaged; only the tool stamps `verified`, storing date, engine, report and a
   fingerprint of the normalised content. Any later edit changes the fingerprint, so "changed after review" is
   *derived*, never remembered by a human. A purely mechanical edit is re-stamped with a stated reason.
7. **Independent review** (**exists**): a different model family, with internet access, in a clean context; it may
   read evidence (files, code, git diffs, sources) but not other people's conclusions before its own verdicts; the
   report header records network, shell access and contamination, and the stamp refuses reports that fail.
8. **Harness neutrality** (**exists** as a rule). Any agent harness or by hand: tools are plain scripts with stdout
   and files; harness folders hold only thin generated wrappers. Rules name *kinds of work* ("cheap model for
   mechanical work", "strongest model of another family for the second opinion"); concrete model names appear only in
   a mapping table of the contract.

```mermaid
flowchart LR
    A[1 skeleton] --> B[2 sources] --> C[3 text] --> D[4 automatic checks]
    D --> E[5 cross-check] --> F[6 external review] --> G[7 triage + stamp: verified]
    D -.defect.-> C
    D -.key unresolved.-> B
    E -.source wrong.-> B
    E -.text distorts.-> C
    G -.edit touches a load-bearing claim.-> D
```

The flow is a draft of the reference project's design; which steps become tools is decided after its pilot.

## 3. How a project attaches it

azvedi borrows only the **attachment model** from akmon (§7): carrier, mount modes, a record file, `init` / `sync` /
`verify` / `update`, a core without dependencies. The study logic is azvedi's own. All of this is design-only.

- **Carrier and pin.** A Python wheel; the project lists it in a *development* dependency group, pinned by git tag:
  `azvedi @ git+<repository>@vX.Y.Z`. Until the repository has releases, a local `path` dependency is allowed.
- **Commands** (one console program, `azvedi`):

  | Verb | What it does |
  |---|---|
  | `init` | creates `study.toml`, a tree skeleton, the method connection |
  | `sync [--check]` | materialises the method texts and harness wrappers; never touches hand-written text; `--check` reports drift (for CI) |
  | `verify` | reports: contract valid, record consistent, no drift; writes nothing |
  | `update [--ref vX.Y.Z]` | moves the pin, prints `Breaking`/`migration` lines from the changelog, then syncs; never commits |
  | `status` · `review` · `stamp` · `restamp` · `ingest` · `migrate` | review and status tooling (**exists** as one script) |
  | `check` · `sources` · `charts` · `reader` | links, terms, rule anchors, source keys; charts; the reader (**exist** in parts) |
  | `plan` · `claims` · `stage` | the plans, the claim register, the stage mark (design-only) |

- **Mount modes.** v1 proposes `package` (permanent, git tag), `path` (local, during migration), `vendored` (a copy,
  offline). `submodule` / `subtree` wait for a consumer (open decision D-MODES).
- **Record file.** `.azvedi.toml`, written only by the tool: version, mount mode, last sync, the materialised files
  with hashes. It is separate from `study.toml`, which a human writes (D-RECORD).
- **What `sync` materialises.** A folder `_azvedi/method/` with the English method texts and a managed block in
  `AGENTS.md` between `<!-- azvedi:imports -->` and `<!-- /azvedi:imports -->` that imports it (a committed import
  cannot point into a versioned virtual-environment path); generated harness wrappers. Hand-written text outside
  the block is preserved. Whether to commit the generated copy is open (D-METHOD-DELIVERY).
- **Stdlib core, optional extras.** The core (`contract`, `status`, `review`, `sources`, `plan`, `checks`) imports
  only the standard library, so `check`, `status`, `verify` and `sync` run in CI and pre-commit before any extras
  are installed. Extras: `azvedi[charts]` (plotly, numpy, kaleido), `azvedi[reader]` (a small web stack for the
  reader). The engine core needs no more than `tomllib` (Python 3.11), but the project manifest states one floor for
  package and dev tools together, and the akmon dev pin (v0.4.0) needs 3.12 — so the project floor is **3.12**; the
  3.11 engine floor can return only if the dev dependency ever moves to its own environment.
- **State stays in the project.** Review reports, the claim register, the source-copy cache, working briefs and logs,
  the reader's state file. The package holds no state of its own.

```text
pyproject.toml, dev group:  azvedi @ git+<repository>@v0.3.0      <- version pin (mode package)
azvedi init --mode package  -> .azvedi.toml, study.toml (skeleton), _azvedi/method/, block in AGENTS.md
azvedi sync [--check]       -> aligns what was materialised to the pinned version
azvedi verify               -> reports; changes no file
azvedi update --ref v0.4.0  -> moves the pin, prints Breaking/migration, then sync; the owner commits
```

### Minimal `study.toml` (a different topic)

A learner studies one subject, no deadline, material in English. Everything else takes the package defaults
(status words `draft` / `verified`, English). The source design abbreviates this on one line; it is expanded here.

```toml
schema = 1

[goal]
kind = "learn"              # learn | revise | interview; no deadline here

[audience]
profile = "unsystematic"    # experience exists, theory has gaps (the one profile in v1; D-PROFILES)

[language]
texts = "en"                # the learner's language: material, plans, chat, reader interface

[layout]
unit_root = "notes"         # notes/<section>/<subtopic>/README.md

[rules]
agents = "AGENTS.md"        # own topic: an empty map = one "theme" for the whole repository
```

The full contract of the reference project also sets: deadline and hours per week, layout details, status words,
evidence kinds and authority classes, source schemes and corpora, review engines and where reports go, a
model-by-kind-of-work table, and the reader's interval ladder. A project states a fact in one place: the list of
themes lives only in the rules map, not in `study.toml`.

## 4. What stays in the project, what the package provides

| Area | Package (azvedi) | Project |
|---|---|---|
| Method texts (authoring, evidence, review, status, sources) | English, versioned, materialised by `sync` | the managed import block only |
| Subject matter: themes, questions, formulas, data, charts' content | none | all of it |
| Contract | parser, validation, defaults | `study.toml`, the rules map and per-theme rules |
| Status and stamp | fingerprint, `status`, `review`, `stamp`, `restamp`, progress-table generation | the reports it produces, the material itself |
| Sources | key grammar, cache and copy naming, checks, resolver | the manifest, the registry of private corpora, the copy cache |
| Checks | links, term format, rule anchors, source keys, statuses | which scopes they run on (lists), exceptions |
| Charts | page style, sliders, PNG export, gallery, screenshot | each subtopic's chart generator (content), palette and names as parameters |
| Reader and revision ladder | reader program, route parser, ladder logic | the reader's state file, the route list |
| Plans | the algorithms and output format | goal, deadline, pace; the tree they are built from |
| Harness wrappers (agents, skills) | templates; `sync` generates them from the model-mapping table | hand-written, topic-specific skills |
| Market data, topic code | none (not moved: a loader adapted from a GPL project, licence reasons) | all of it |

## 5. Status and open decisions

**Status: design stage. Nothing is implemented in this repository.** What exists is the reference project's code and
rules; moving it is a staged migration with a parity baseline (the fingerprint of every stamped document must not
change, otherwise all verified material would become "changed after review"). The claim register and the stage
pipeline wait for the owner's decision on a pilot in the reference project — the package must not freeze a process
that is still changing. Development preparation landed 2026-12-05 (§8): the `azvedi` 0.0.0 skeleton with one smoke
test, the akmon dev layer, CI running `akmon sync --check` and `akmon verify --strict`. The M0 baseline of the
reference project is not taken; no migration step has started.

Open decisions (names only; recommendations live in the source design, nothing here is promised):
D-RULES-LANG, D-REPO-LICENCE, D-EXTRAS, D-CORE-STDLIB, D-MODES, D-RECORD, D-METHOD-DELIVERY, D-PILOT-ORDER,
D-MIGRATION-ORDER, D-PROFILES, D-PLAN-STATE. Note on D-REPO-LICENCE: the source design leaned to a private repository;
this repository is public under Apache-2.0, which settles the repository, not the reference project's data.

## 6. Plans (design-only)

Inputs: the tree (themes → sections → subtopics, prerequisites), material status, the reader's state
(ready / to repeat / not done, interval box, deadline), the goal and weekly hours. Output: a table "period →
subtopics → why this order", as a Markdown file and as JSON for the reader, in the learner's language, ISO dates.

- **Study:** topological order by prerequisites within a chosen route, cut by hours per week; with
  `--prefer-verified`, drafts are marked "not verified" and placed after verified ones only where prerequisites tie.
- **Revision:** overdue by the ladder first, then "to repeat", then ready by ascending box. Spaced repetition is an
  option, not a promise: the package reads the ladder's state and builds a queue, it does not learn from answers.
- **Preparation by date:** needs a deadline; built backwards — coverage, oral answers, last-week revision.

Plans are produced by **code only** (reproducible, tested); an LLM helps with the *inputs* (a skeleton for a new
topic, prerequisites and weights extracted once and reviewed by a human) and never chooses the order or the dates.

## 7. Skills the package ships

Notation and layout follow akmon's design for the skills a package ships: a skill is a directory
`skills/<name>/SKILL.md` with frontmatter `name`, `description`, `metadata.owner` (the owning repository, never a
person); it holds only what a consumer's agent needs (choices, traps, how to read a result), cites only what ships
with the package, and is self-sufficient because the package carries no `docs/`. The skill is named by topic inside
the package; the consumer sees it as `<prefix>-<name>`, the prefix taken from the distribution name (so, `azvedi-…`).
A skill is changed in the commit that changes the code it describes. Which skills are built follows the
reference project's pilot: the source design prefers one thin wrapper per harness pointing at stage texts over a skill
per stage; the list below is the *candidate* set.

| Skill (topic name) | What it covers | State |
|---|---|---|
| `author` | write one subtopic by the method: skeleton and claim register, sources, text; stage briefs for cheaper models; the reader-depth and evidence norms to apply | design-only (the reference project has one topic-specific authoring skill) |
| `verify` | stage 5: open the original per source key, check each load-bearing claim and its conditions, write outcomes to the register | design-only |
| `review` | run the external second opinion (single or both engines), triage findings, stamp; pre-check inside a session | exists in the reference project as a wrapper over the review tool |
| `plan` | build a study / revision / preparation / author plan from the tree and the reader's state | design-only |
| `draft` | capture an idea met in the wild into a holding pen with a "where could it go" table, without writing a subtopic | exists in the reference project |

**How a project gets them.** The package carries `templates/skills/*/SKILL.md`; `azvedi sync` generates the harness
folders (`.claude/`, `.qwen/`) from them by the model-mapping table of the contract, marks generated files, and leaves
hand-written skills untouched. A skill is shipped through the build configuration, not by a copy step. (design-only;
that `sync` applies the prefix is adopted from akmon's convention as a proposal, not yet a decision of this design.)

## 8. Developing azvedi itself

azvedi is developed with **akmon** (public, `akumidv/ai_akmon`), an agent-tooling standard: roles, rules, guardrails,
review. akmon is attached to azvedi as a development dependency the same way akmon attaches to any project: pinned in
a dev group (`"akmon @ git+https://github.com/akumidv/ai_akmon@vX.Y.Z"` until akmon publishes to PyPI), then
`akmon init --mode package` writes the record, the akmon block in azvedi's `AGENTS.md` and its dev layer, and
`akmon sync --check` / `akmon verify --strict` run in CI. akmon's document layout applies: decisions in `docs/adr/`,
living designs in `docs/design/` (this file), process and evidence in the dev layer.

**Done 2026-12-05:** attached at akmon v0.4.0 — `akmon init --mode package --archetype package --language python`.
The dev pin is a git install from the public repository,
`akmon @ git+https://github.com/akumidv/ai_akmon@v0.4.0` (until akmon publishes to PyPI); the tag resolves to commit
`111f850`, the same commit the owner's local checkout carried, so the akmon version is unchanged and a clean runner
installs what this project was attached at — no dependency on one machine's layout. Consequence recorded where it
bites (§3): the shared manifest gives one `requires-python` to package and dev tools, akmon needs 3.12, so the project
floor is 3.12. `[test].runner = "uv run pytest"` is pinned in `_aitna/.akmon.toml`; `akmon verify --strict` passes
(71 OK, no WARN — the one WARN this line carried, Codex hook re-approval via `/hooks`, is now green).

**Boundary.** Only akmon's *model* is used to develop azvedi. azvedi's own logic — the study method it ships — is not
akmon's and is not overlaid with akmon's roles or rules; a consumer of azvedi does not get akmon through azvedi.
(This is how the source design treats it too: akmon supplies the attachment model, nothing of the engine.)

## 9. Derived documents

This design is the source of two files, both written 2026-12-05; each keeps living under its own rules and is updated
with the design, not instead of it:

- **`AGENTS.md`** (for developers and agents working on azvedi; delivered through akmon): the project goal (§1–2), the
  boundary of what is and is not in the package (§4), the package layout and stdlib-core rule, the migration
  principle "parity before removal", the language principle (English working docs, learner's language for
  material), the harness-neutrality rule, the pointer to akmon for development process (§8).
- **`README.md`** (for users attaching azvedi): the pitch (§1), the three plans in plain words (§2, §6), the
  attachment steps and commands (§3), the minimal `study.toml`, the table of what the project keeps (§4), the status
  honestly stated (§5), the skill list (§7).

## 10. Name

**azvedi** is the one name: repository, project and Python package. The split this design first carried — a repository
name of its own plus `azvedi` as the working package name — was dropped when the repository was renamed to the package
name. The word is the first letters of the Russian alphabet, "аз, веди" ("I know"). Availability of the name on the
package index was not verified by this design.
