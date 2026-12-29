# Architecture decision records

Thematic ADRs of azvedi. Each block records a commitment the owner accepted; the reasoning, the structure and the open
questions stay in the design, [azvedi.md](../design/azvedi.md) (§ Decisions taken maps every code to its block).

- [0001 — Trust loop](0001-trust-loop.md): D01 D-DIGEST · D02 D-EDITORIAL · D03 D-METHOD-VERSION · D04 D-STAMP-GATE, D-CHANGE-BASE ·
  D05 D-REVIEW-RECORD · D06 D-REVIEW-MODES · D07 D-ENGINE-ADAPTER · D08 D-REVIEW-ROUNDS ·
  D09 D-REVIEW-RECORDS, D-ARTICLE-DATA · D10 D-REVIEW-SEVERITY, D-REVIEW-LATE ·
  D11 D-PLAN-IN-TOML · D12 D-REVIEW-OUTCOME · D13 D-CHANGE-MAJOR ·
  D14 D-PLAN-OLD · D15 D-STAMP-RUNS · D16 D-GENERAL-PHRASES ·
  D17 D-PHRASE-LEVEL · D18 D-FIX-WORDING · D19 D-FIX-CHECK, D-FIX-CHECK-RULE
- [0002 — Evidence](0002-evidence.md): D01 D-OFFLINE · D02 D-CORROBORATE · D03 D-CARDS · D04 D-CLAIMS ·
  D05 D-FRESHNESS · D06 D-CLAIM-SOURCES · D07 D-CITE-FORM, D-CITE-OLD ·
  D08 D-SRC-WINDOW, D-SRC-LABEL, D-SRC-INDIRECT · D09 D-LINK-WEB, D-LINK-LOCAL ·
  D10 D-SRC-WATCH, D-SRC-DOWNLOAD · D11 D-CLAIM-STATEMENT · D12 D-SRC-GIT · D13 D-PLAN-TOPICS
- [0003 — Graph, similarity and plans](0003-graph-similarity-plans.md): D01 D-GRAPH-STATE · D02 D-GRAPH-V1 ·
  D03 D-DECISION · D04 D-PROPOSALS · D05 D-TRACKS · D06 D-GRAPH-ENGINE · D07 D-PLAN-LINKS · D08 D-PREREQ-FORM ·
  D09 D-TRACK-FORM · D10 D-LEARNER-STATE, D-PROGRESS-PLACE · D11 D-EFFORT · D12 D-BYDATE-REST ·
  D13 D-READER-ROUTES, D-READER-SELFCHECK
- [0004 — Migration](0004-migration.md): D01 D-PILOT · D02 D-RUBRIC-MAP · D03 D-PY-FLOOR · D04 D-EXTRAS-ORDER ·
  D05 D-M0-SLICE · D06 D-A17-FAST · D07 D-NEXT-RELEASE, D-READER-PORT
- [0005 — Packaging and attachment](0005-packaging-attachment.md): D01 D-CORE-STDLIB · D02 D-EXTRAS · D03 D-MODES ·
  D04 D-RECORD · D05 D-METHOD-DELIVERY · D06 D-PROFILES · D07 D-RULES-LANG ·
  D08 D-SKILL-MODEL · D09 D-RULES-LAYERS, D-RULES-SELFCHECK, D-RULES-SEARCH, D-RULES-REST, D-RULES-COVERAGE ·
  D10 D-RULES-SEVERITY · D11 D-METHOD-CONTENT · D12 D-AGENTS-BLOCK (replaces D05)
- [0006 — Token economy](0006-token-economy.md): D01 levels of work · D02 tools before tokens, verifiable worker
  output · D03 escalation on signal, budgets · D04 pay once, cache-stable packs, short outputs (owner directive) ·
  D05 D-DELEGATE-HOOK · D06 D-WORK-ROUTES, D-WORK-TABLE, D-REVIEW-FALLBACK · D07 D-WORK-KINDS
- [0007 — Scope and review independence](0007-scope-and-review-independence.md): D01 scope as a verifier-level
  separate task with a package preamble · D02 review independence, same-family clean-context fallback (owner
  directive) · D03 D-OUTLINE-ACCEPT · D04 D-OUTLINE-DUAL ·
  D05 D-REVIEW-LEVELS · D06 D-REVIEW-PASSES, D-REVIEW-MIXED · D07 D-GAP-CHECK · D08 D-SECTION-REVIEW ·
  D09 D-COURSE-SCOPE
- [0008 — Identity and language](0008-identity-and-language.md): D01 D-UNIT-PATHS
- [0009 — The local library](0009-library.md): D01 D-LIB-HOME · D02 D-LIB-KEY · D03 D-LIB-SCOPE · D04 D-LIB-PLACES ·
  D05 D-PAPER-LIB
