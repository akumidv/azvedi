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
- A4 · effort model for plans · active · effort calibration open; unit of measure set in design §11 · [detail](../docs/review/2026-12-06-project-review.md#plans-effort)
- A8 · concept declaration syntax · deferred · design how a concept, its synonyms and its domain are written in files · [detail](../docs/design/study-graph.md#91-how-concepts-are-declared-in-files-with-synonyms-and-domains--unfinished-a8)
- A9 · computed material verifies prose · deferred · design formulas, numbers and charts as graph members that check the text · [detail](../docs/design/study-graph.md#92-computed-material-as-graph-members-that-verify-the-text--unfinished-a9)
- A17 · consolidated design, spec and plan · active · ADR 0001–0008 accepted; external review dispositioned; plan's M0 slice starts at A17.1 · [detail](../docs/design/azvedi.md#resume-point)
- C2 · CI runs tests and lint · active · add a pytest and ruff job before A17.2 starts · [detail](../docs/review/2026-12-06-azvedi-v1-review-qwen4.md)
