---
name: azvedi-author
description: Writing study material in this project. Use it to write a topic, subtopic, article or study notes as a unit, or to rework an old unit, with its claims backed by sources.
metadata:
  owner: azvedi
---

# Author a unit

Write `azvedi ...` commands the way this project runs azvedi (in a uv project `uv run azvedi ...`). The method is
`author.md` and `content.md` in the folder printed by `azvedi path method`; read both before writing. The project's own rules (section
order, style, extra blocks) win over this skill and over the method. `study.toml` names the language of the texts and
where units live.

**Before the first step read `delegate.md` in the method folder:** the main session directs and accepts, an economical model
reads, a mid-level model writes. Read it again after the context was compacted.

## Steps

1. **New unit:** `azvedi new <unit path> --title "<title>"` writes `README.toml` (with the commented `[plan]`),
   `README.md` and `solution.md` and never overwrites a file. An old unit is reworked in place;
   when it has no `[plan]`, `azvedi new <unit path> --plan` adds one, filled by an agent that has not read the article (`author.md`,
   "An article that has no plan yet").
2. **Plan first:** in `[plan]` of `README.toml` set `author_family`, the outcome, the prerequisites, the example, the
   self-check and one `[[plan.claim]]` per statement the outcome depends on, with its text in `statement`, naming the source keys it rests on in `sources`.
3. **Sources before prose:** look in the learner's local library (`azvedi library find WORDS...`), then in the project's
   source copies, then on the network. Cite only a place you opened; model memory is not evidence. A site that refuses you
   goes to the skill `azvedi-sources`, not off the list. Narrow or drop a claim
   you cannot support.
4. **Write** the article and mark each claim with `<!-- azvedi:claim ID -->`. After a statement taken from a source put its
   number and place, `[1, §12.2.4]`; the sources are a numbered list with keys. Your own reasoning carries no number.
5. **Check:** `azvedi check <unit id>`; fix every `ERROR`, read every `note`. Add `--run` when the plan declares
   executions: it runs them from the project root and compares the numbers they print.
6. **General phrases:** before the first review have an economical agent that did not write the text look for a counterexample to every general
   statement and piece of advice (`author.md`, step 6); the main session decides on what it returns.
7. **State:** `azvedi status <unit id>`. Leave a new unit as a draft; only a review and `azvedi stamp` make it verified.

When only the project's owner can decide something, ask as `questions.md` in the method folder says.
