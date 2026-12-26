---
name: azvedi-review
description: Verification of study units in this project. Use it to review a unit by an independent engine, to handle the findings of a review, to stop a fix-and-review loop, and to mark a unit verified.
metadata:
  owner: azvedi
---

# Review a unit

Write `azvedi ...` commands the way this project runs azvedi (in a uv project `uv run azvedi ...`). Read `revise.md` in
the folder printed by `azvedi path method` before acting on findings. The project's own rules win over this skill.

**Before the first step read `delegate.md` in the method folder:** who fixes, who decides and who accepts. Read it again
after the context was compacted.

## Steps

1. **Review:** `azvedi check <unit id>` must be clean; then `azvedi review <unit id>` (`--engine NAME` picks one). It needs
   an engine in `study.toml` of another family than `author_family` of `brief.md`, and a local copy of every cited source.
   Each engine `[engines.NAME]` sets `level = "verifier"` (a stamp needs one; a `"worker"` engine runs only when named
   with `--engine`, its report is kept and gives no stamp), `model = "the exact model id"` and, optionally,
   `effort = "medium"`; `azvedi check` notes an engine that lacks `level` or `model`, and `review` refuses it before any
   model call. It calls that engine, which costs money or quota, and runs the commands of `[[execution]]` in the project.
   When the engine fails, the review stops with its reason: start another engine only when the project's owner says so.
2. **Read** `report.md` in the run folder it prints.
3. **Decide on every finding.** The author of the unit never decides on findings: an independent agent or the owner does.
   Record each decision in the run's `result.toml`:

   ```toml
   [[disposition]]
   finding = "finding-id"
   decision = "rejected"   # fixed | rejected | deferred
   reason = "why"
   by = "verifier"         # verifier | human
   ```

   Their reasons stay in the unit's data file; the next reviewer gets them as `remarks.md`.
4. **Fix by narrowing.** Changed text needs a new review: a run only stamps the text it saw. A `blocking` finding stops
   the stamp however it is decided, and so does a `major` one marked `fixed` in the run that found it.
5. **Rounds:** `review` says `round N of M`; at the last one stop as `revise.md` says.
6. **Mark verified:** `azvedi stamp <run folder name>`: a stamp and the word `verified` are never written by hand. It
   writes the `[review]` table into `README.toml` beside the article — commit it with the unit; the run folders git ignores.

`azvedi restamp <unit id> --basis` moves a stamp when `azvedi status` says `digest-basis-changed`: the contract's digest
settings changed, the text did not.
