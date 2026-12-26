# TASKS — project backlog

The single backlog for this project. **Index, not a document:** one line per task, detail by
reference; a finished entry moves to `TASKS_ARCHIVE.md`. No dates — git history is the
timeline. Format (akmon `pipelines/tasks.md`):

`- <id> · <title> · <status> · <goal, 12 words max> · [detail](link)`

The id is typed — `A` architecture · `C` code · `N` analysis · `L` learning · `V` release —
and the owning role follows from that letter, so it is not a separate field. Status is one of
`active | blocked | deferred | done`.

- A4 · effort model for plans · active · effort calibration open; unit of measure set in design §11 · [detail](../docs/review/project-review.md#plans-effort)
- A8 · concept declaration syntax · deferred · design how a concept, its synonyms and its domain are written in files · [detail](../docs/design/study-graph.md#91-how-concepts-are-declared-in-files-with-synonyms-and-domains--unfinished-a8)
- A9 · computed material verifies prose · deferred · design formulas, numbers and charts as graph members that check the text · [detail](../docs/design/study-graph.md#92-computed-material-as-graph-members-that-verify-the-text--unfinished-a9)
- A17 · consolidated design, spec and plan · active · ADR 0001–0008 accepted; external review dispositioned; spec accepted; A17.1 done; 0.1 (A17.19) built with its review fixes; A17.3 stamp built except its `check` rules, which wait for the trial; A17.4 one source-key grammar in `check` (R8.1, R8.2); minimal A17.4 + A17.5 (local copies as text, full review through Codex) built and run once on a real unit · [detail](../docs/design/azvedi.md#resume-point)
- A17.20 · local library: one catalogue over several places · active · design and ADR 0009 accepted; catalogue, hints, full-text `find`, `read`, `lib:` keys and the skill built and run on the owner's books; 83 works described and accepted; the mark `general` built, the books sorted into folders, six places connected · [detail](../docs/design/library.md)
- A17.6 · mechanical checks: findings of the authoring trial · active · `check --run`, counts of what was checked, allowed values in the brief (R13.15–R13.18) built and accepted; next: a source named per claim (D-CLAIM-SOURCES waits for the owner) and the project's own checks · [detail](../docs/specs/azvedi.spec.md)
- A17.5 · review: engine levels and the kind of independence shown next to `verified` · active · ADR 0007 D05 accepted; levels, model, effort and spend built (R12.13–R12.15, R12.17, R12.18) and the article's data file (ADR 0001 D09, R41); the changes-only mode built (R6.18–R6.22, R24.4, R24.9, R24.10, R24.13–R24.15, R12.19), its trial done (measurements, runs 38–43); rules that let a review end built (ADR 0001 D10; R12.20, R12.21, R6.23, R24.16, R24.17), next their check on the original text of one article; then `[review].rules` (ADR 0005 D09), the plan in the data file (ADR 0001 D11) and a replacement for an engine that is down (ADR 0006 D06); passes and `mixed` (D06, R12.16) by [measurements](../docs/measurements/README.md) · [detail](../docs/adr/0007-scope-and-review-independence.md#d05)
- A17.13 · reader: `azvedi status --json` for the consumer's own reader first, the port later · active · the command built and accepted; the reference's reader shows the article states from it; its server has no `azvedi`, so no badges there until the first release is installed in the image (owner's choice); the port is not started · [detail](../docs/specs/azvedi.spec.md)
- A17.21 · sources gathered with the learner: `azvedi sources todo|mark|add` and the skill `azvedi-sources` · active · commands and skill built and accepted, in use on one article of the reference; labels of unread sources (ADR 0002 D08, R43) and links from an entry to the source (D09, R44) built; next: `[labels]` in the reference and the links in its reader · [detail](../docs/design/sources-with-user.md)
- A17.22 · delegation: the main session directs, cheaper levels read and write · active · method `delegate.md` and the skills say it; the hook of ADR 0006 D05 built and accepted, reading bounds confirmed on recorded sessions; switched on in the reference with `enforce`; next: see from its sessions whether the denials hold; then `[work]`, executors by kind of work (ADR 0006 D06) · [detail](../docs/design/azvedi.md#16-token-economy--a-verifier-orchestrates-workers-execute)
