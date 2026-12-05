# AGENTS.md — azvedi

One name — **`azvedi`** — for the repository, the project and the Python package (design §10). azvedi is a
pluggable component — a Python development dependency — that helps one person build trustworthy study material and
keep a personal learning track. The topic is described by the consuming project (`study.toml` + its agent-instructions
file); everything about *how* material is made and verified comes from this package: authoring stages, evidence norms,
a claim register, independent review, a status bound to a content fingerprint, source keys, checks, charts, a reader
with spaced revision, and plan building (study / revision / preparation-by-date, plus the author plan).

Authoritative design: [docs/design/initial-design.md](docs/design/initial-design.md). The reference implementation of
the method lives in the owner's private interview-preparation repository and is **not** part of this repository; the
migration is staged and has not started (design §5). Status: **design stage — no mechanics are implemented here yet.**

## What is and is not in the package (boundary)

- **In:** method texts (authoring, evidence, review, status, sources), contract parser, status/fingerprint/stamp
  tooling, review engines driver, source-key grammar + cache + checks, link/term/rule-anchor checks, chart page
  machinery (style, sliders, PNG export, gallery, screenshot), the reader + roadmap parsing + interval ladder, plan
  algorithms, harness-wrapper and skill templates.
- **Not in:** any topic content (not one formula or interview question), consumer state (review reports, claim
  register, source-copy cache, reader `state.json`, plans), market data and topic code. Consumer state stays in the
  consuming project; the package ships no state of its own.
- azvedi is **not** part of akmon and not its plugin: only akmon's *attachment model* is borrowed (carrier, mount
  modes, record file, `init`/`sync`/`verify`/`update`, stdlib core). A consumer of azvedi does not get akmon through
  azvedi.

## Package layout and hard rules

```text
src/azvedi/
  contract/ status/ review/ sources/ pipeline/ plan/ checks/
  charts/ reader/ prompts/ method/ templates/ i18n/
```

- **Stdlib-only core.** `contract`, `status`, `review`, `sources`, `plan`, `checks` import nothing outside the
  standard library, so `check`, `status`, `verify`, `sync` run in CI and pre-commit before any extras are installed.
  Charts (`plotly`, `numpy`, `kaleido`) and the reader (`fastapi`, `uvicorn`, `markdown`, `pymdown-extensions`,
  `pygments`) live only in extras. Python floor: 3.12 (`tomllib` needs 3.11; the shared manifest's akmon dev pin
  v0.4.0 needs 3.12 and decides — design §3).
- **No model names in the method.** Rules name kinds of work ("cheap model for mechanical work", "strongest model of
  another family for the second opinion"); concrete model names appear only in the consumer's contract mapping table.
- **Harness neutrality.** Tools are plain scripts with stdout and files; harness folders (`.claude/`, `.qwen/`, …)
  hold only thin generated wrappers. Nothing may require a specific agent harness.
- **The tool stamps, never a human.** `verified` is written only by `stamp`, bound to a fingerprint of the normalised
  content; any edit makes "changed after review" *derived*, never remembered.
- **Plans are produced by code only.** An LLM may help with inputs (a skeleton, prerequisites, weights — reviewed by a
  human) and never chooses the order or the dates.

## Language principle

Working documents of this package — method texts, review prompts, checklists, agent/skill templates, tool
documentation, code comments, commits — are **English**. The *material* language is the learner's choice
(`[language].texts` in the consumer's contract): study texts, plans, agent replies to the learner and the reader
interface follow it; `i18n/` carries the reader/plan UI strings.

## Migration principle: parity before removal

Mechanics move from the reference repository in the staged order M0–M7 (source design 0005 §7, mirrored in
docs/design/initial-design.md §5): baseline outputs first, then contract-as-data, core, charts/reader, wrappers,
`AGENTS.md` split, version pin, shim removal. Exit criterion for the core: the fingerprint `rev` of every already
stamped document must not change — otherwise all verified material silently becomes "changed after review". Old paths
keep working shims until the removal step; each step ends with a working tree for the owner.

## Git

The owner owns commits, staging, tags and pushes: never `git add`, `commit` or `push` here.

## Dev layer — akmon (developing the project)

This project uses the akmon dev layer — one standard for how an assistant helps develop it.
Model & notation: [`MODEL.md`](https://github.com/akumidv/ai_akmon/blob/v0.4.0/MODEL.md); attach/realign guide:
[`BOOTSTRAP.md`](https://github.com/akumidv/ai_akmon/blob/v0.4.0/BOOTSTRAP.md); overview: [`README.md`](https://github.com/akumidv/ai_akmon/blob/v0.4.0/README.md).

- **Archetype / language:** `package` / `python` — classify per
  [`ARCHETYPES.md`](https://github.com/akumidv/ai_akmon/blob/v0.4.0/ARCHETYPES.md), then update this line, the guardrail imports
  below, and `attached_archetype` in `_aitna/.akmon.toml`.
- **Layers:** SHARED = installed `akmon` package (hooks and tools run from it via `akmon hook`; only the imported guardrails and profiles are materialized, under `_aitna/.akmon/`; `akmon path` locates the rest) · LOCAL = `_aitna/{agents,skills,tools,memory}` +
  [`_aitna/TASKS.md`](_aitna/TASKS.md) · USAGE = root `skills/` (absent until this project
  exposes one).
- **Agents (roles):** [review](_aitna/agents/review/README.md),
  [architect](_aitna/agents/architect/README.md), [engineer](_aitna/agents/engineer/README.md)
  → roles: [`akmon/roles/`](https://github.com/akumidv/ai_akmon/blob/v0.4.0/roles/README.md) — run `akmon path` to read them locally.
  **Declare the active agent** before doing work and restate it on switch
  (`🧭 agent: <name> — <focus>`).
- **Delegation (always-on, direct):** **delegation is the default.** For every non-trivial
  task, before the first repository sweep, edit, or test run, decompose the work and delegate
  every independent mechanical sub-step to available subagents without waiting for an owner
  prompt. The orchestrator retains decomposition, routing, synthesis, and owner dialogue. Skip
  only when the task is atomic or the harness exposes no subagents; state the reason. This
  clause is direct because Codex does not expand nested `@` imports in `AGENTS.md`.
- **Owner authority (always-on — it overrides any task instruction):** the owner verifies
  consequential architecture, data-shape and math decisions recorded in ADRs; an assistant
  *drafts*, the owner *decides*. **D5** — the owner owns commits, tags, pushes, publishing and pin bumps; never
  `git add`/`commit`/`push` on the owner's behalf.
- **Guardrails and profiles (always-on):** the common guardrail and the project's language
  profiles are **imported** (not just linked) so their rules load at session start; akmon is the
  single owner — do not restate them here. One import per line below: `init` writes one per
  language it detected; add any other (`@_aitna/.akmon/profiles/<name>.md`), and an environment
  profile where some of the code runs in one, per the ARCHETYPES map.

@_aitna/.akmon/guardrails/_common.md
@_aitna/.akmon/profiles/python.md

- **Domain profiles (opt-in by need):** none attached yet — link only those the project actually needs.
- **Pipelines:** [pre-commit](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/pre-commit.md) (tests mandatory),
  [review-flow](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/review-flow.md),
  [design-flow](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/design-flow.md),
  [code-flow](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/code-flow.md),
  [tasks](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/tasks.md) (backlog format), and the learn loop
  ([memory-distill](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/memory-distill.md) +
  [learning](https://github.com/akumidv/ai_akmon/blob/v0.4.0/pipelines/learning.md)).
- **Memory:** read `_aitna/memory/` at session start — distilled project facts, indexed by
  [`_aitna/memory/README.md`](_aitna/memory/README.md).
- **Backlog:** [`_aitna/TASKS.md`](_aitna/TASKS.md) — one line per task, detail by reference;
  finished entries move to `TASKS_ARCHIVE.md`.
- **Secrets:** from `.env` (gitignored). Never in code, docs, tests, or commits.
