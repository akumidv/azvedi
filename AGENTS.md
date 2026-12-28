# AGENTS.md — azvedi

The repository, project and Python package share the name **`azvedi`**.
See [README.md](README.md) for the project's purpose and learning workflow.

Authoritative design: [docs/design/azvedi.md](docs/design/azvedi.md); accepted commitments: [docs/adr/](docs/adr/README.md);
functional results: [docs/specs/azvedi.spec.md](docs/specs/azvedi.spec.md). The reference implementation of
the method lives in the owner's private exam-preparation repository and is **not** part of this repository; the
migration is staged (design §15). Status: the authoring slice 0.1 (`azvedi new`, `check`, `status`) and a
**minimal review** (`review` in full mode only, `stamp`, `restamp --basis`) are built; the code behind an article is
rerun in the project itself, not in a sandbox, and source freshness and E6 are not built. Attachment is built:
`init`, `sync` and `verify` keep the block in `AGENTS.md`, the skill stubs, the hook and the record `.azvedi.toml` (with `path`);
`update` moves the pin to a release.

## What is and is not in the package (boundary)

- **In:** method texts (authoring, evidence, review, status, sources), contract parser, status/digest/stamp
  tooling, review engines driver, source-key grammar + cache + checks, link/term/rule-anchor checks, chart page
  machinery (style, sliders, PNG export, gallery, screenshot), plan algorithms with route parsing and the
  interval ladder (`plan/`), the reader, harness-wrapper templates and the skills (root `skills/`, ADR 0005 D08).
- **Not in:** any topic content (not one formula or interview question), consumer state (review reports, claim
  register, source-copy cache, reader `state.json`, plans), market data and topic code. Consumer state stays in the
  consuming project; the package ships no state of its own.
- azvedi is **not** part of akmon and not its plugin: only akmon's *attachment model* is borrowed (carrier, mount
  modes, record file, `init`/`sync`/`verify`/`update`, stdlib core). A consumer of azvedi does not get akmon through
  azvedi.

## Package layout and hard rules

```text
src/azvedi/
  contract/ status/ review/ sources/ checks/ graph/ plan/ similarity/ metrics/ attach/ library/
  method/ templates/ i18n/          # data
  reader/ charts/                   # extras
skills/                             # the shipped skills, one source each; in the wheel as azvedi/_tree/skills
```

- **Stdlib-only core.** Every package except `reader/` and `charts/` imports nothing outside the standard library, so `check`, `status`, `verify`, `sync` run in CI and pre-commit before any extras are installed.
  Charts (`plotly`, `numpy`, `kaleido`) and the reader (`fastapi`, `uvicorn`, `markdown`, `pymdown-extensions`,
  `pygments`) live only in extras. Python floor: 3.12 (`tomllib` needs 3.11; the shared manifest's akmon dev pin
  v0.4.0 needs 3.12 and decides — ADR 0004 D03).
- **No model names in the method.** Rules name kinds of work ("economical drafting", "independent review");
  concrete model names appear only in the consumer's contract mapping table.
- **Harness neutrality.** Tools are plain scripts with stdout and files; harness folders (`.claude/`, `.qwen/`, …)
  hold only thin generated wrappers. Nothing may require a specific agent harness.
- **The tool stamps, never a human.** `stamp` writes `verified` for the accepted revision. The tool derives
  "changed after review" from a digest mismatch. The design defines explicit handling of changes to evidence.
- **Token economy (design §16, ADR 0006).** Tools before tokens; mechanical reading, source search and quote
  extraction run at the `worker` level and return only tool-verifiable facts; judgement (support, rung, review,
  triage) stays at the `verifier` level; escalate one level on a signal; declared budgets stop the run.
- **Plans are produced by code only.** An LLM may help with inputs (prerequisite and outline proposals that a human
  accepts — design §9, §17) and never chooses the order or the dates; unacknowledged model proposals never enter the
  order.

## Language principle

Working documents of this package — method texts, review prompts, checklists, agent/skill templates, tool
documentation, code comments, commits — are **English**. The *material* language is the learner's choice
(`[language].texts` in the consumer's contract): study texts, plans, agent replies to the learner and the reader
interface follow it; `i18n/` carries the reader/plan UI strings. A consuming project runs in its user's language — its
rule files, the topic part of its `AGENTS.md`, its review reports and its study material; only azvedi's own artifacts
are English (ADR 0005 D07).

## Migration principle: parity before removal

Mechanics move from the reference repository in the order of the design's
[§15](docs/design/azvedi.md#15-applying-it-to-the-reference-project) and plan A17: baseline outputs first, then
contract-as-data, core through shims, first stamps, plans, wrappers and the method split, the extras last, version pin,
shim removal. The reference has no stamped unit, so digest v1 replaces the legacy `rev` before the first stamp
(ADR 0001 D01); command outputs other than the digest must match the baseline. Old paths keep working shims until the
removal step; each step ends with a working tree for the owner.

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
  [`_aitna/TASKS.md`](_aitna/TASKS.md) · USAGE = root `skills/` (the skills azvedi gives
  its consumers).
- **Agents (roles):** [development](_aitna/agents/development/README.md) (review, architect, engineer),
  [learning](_aitna/agents/learning/README.md), [release](_aitna/agents/release/README.md)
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

<!-- akmon:imports -->
@_aitna/.akmon/guardrails/_common.md
@_aitna/.akmon/rules/code.md
<!-- /akmon:imports -->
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
