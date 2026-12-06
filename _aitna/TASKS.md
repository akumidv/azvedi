# TASKS — project backlog

The single backlog for this project. **Index, not a document:** one line per task, detail by
reference; a finished entry moves to `TASKS_ARCHIVE.md`. No dates — git history is the
timeline. Format (akmon `pipelines/tasks.md`):

`- <id> · <title> · <status> · <goal, 12 words max> · [detail](link)`

The id is typed — `A` architecture · `C` code · `N` analysis · `L` learning · `V` release —
and the owning role follows from that letter, so it is not a separate field. Status is one of
`active | blocked | deferred | done`.

- A1 · classify archetype and language · active · pick archetype/language per ARCHETYPES.md; import its language profile
- C1 · pin the test runner · active · record `[test].runner` in `_aitna/.akmon.toml`, reusing this project's manager
- A2 · deadline infeasibility rule · active · define prerequisite-closed cut and uncovered banner for preparation plans · [detail](../docs/review/2026-12-06-project-review.md#plans-deadline)
- A3 · integrated preparation budget · active · budget coverage, ladder revision and oral practice against weekly hours · [detail](../docs/review/2026-12-06-project-review.md#plans-deadline)
- A4 · effort model for plans · active · pin effort unit, calibration, companion inclusion and over-week atomicity · [detail](../docs/review/2026-12-06-project-review.md#plans-effort)
- A5 · canonical topological tie-break · active · pin one total order rule so study plans are reproducible · [detail](../docs/review/2026-12-06-project-review.md#plans-effort)
- A6 · prerequisite cycle policy · active · detect cycles each build; resolve per edge kind, human decides · [detail](../docs/review/2026-12-06-project-review.md#plans-cycles)
- A7 · plan rebuild as drift recovery · active · state plans as pure functions; rebuild recovers from schedule drift · [detail](../docs/review/2026-12-06-project-review.md#summary-of-spec-gaps)
- A8 · concept declaration syntax · active · design how a concept, its synonyms and its domain are written in files · [detail](../docs/design/study-graph.md#91-how-concepts-are-declared-in-files-with-synonyms-and-domains--unfinished-a8)
- A9 · computed material verifies prose · active · design formulas, numbers and charts as graph members that check the text · [detail](../docs/design/study-graph.md#92-computed-material-as-graph-members-that-verify-the-text--unfinished-a9)
- A10 · prose whitespace normalisation · active · pin prose normalisation, verbatim code bytes and preserved block structure · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
- A11 · rename classification rule · active · classify pure moves editorial only when content identical, links resolve · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
- A12 · covered-paths manifest in stamp · active · record covered paths at stamp so unit scope stays checkable · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
- A13 · editorial classification confirmation · active · independent reviewer confirms editorial class before restamp binds the revision · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
- A14 · evidence watch cadence · active · declare cache refresh cadence and unavailable-source handling in contract · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
- A15 · digest generation marker · active · mark legacy versus new digest in stamp records, preserving parity · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
- A16 · stamp coverage gate · active · refuse stamp when current content drifts beyond the reviewed diff · [detail](../docs/review/2026-12-06-project-review.md#fingerprint-and-editorial-boundary-mechanics)
