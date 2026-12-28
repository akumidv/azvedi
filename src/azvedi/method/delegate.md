# Who does what: spend the strong model on judgement

For the session that talks to the learner. It runs on the strongest and dearest model, and everything it reads or writes
stays in its context and is paid for again on every later step. So it directs, and others read and write.

| Work | Level | Who |
|---|---|---|
| Whatever a command decides: `azvedi check`, `status`, `library find`, tests | tool | the command, no model |
| Reading files, books, logs, reports and chart images; looking for a source; quoting with the place; edits given word for word | worker | an economical model |
| Finding the sources of a plan; writing a unit, its code and charts from a brief; fixing the findings of a review; comparing sources | author | a mid-level model |
| What a unit covers and states: outcome, topics, claims in words, examples ([author.md](author.md), step 2) | verifier | a strong model in a clean context, one unit or several neighbouring ones at once |
| Looking for gaps in a plan before the text is written | verifier | another strong model, or another clean context, not the planner |
| Looking for counterexamples to the general phrases of an article ([author.md](author.md), step 6) | verifier | a strong model that did not write the text, not an economical one |
| Looking for counterexamples to the phrases a fix changed ([revise.md](revise.md), step 3) | verifier | a strong model that wrote neither the text nor the fixes |
| Listing what a new course has to cover ([course.md](course.md)) | verifier | two strong models in clean contexts, neither sees the other's list nor your sections |
| Looking at how a section is cut into units ([section.md](section.md)) | verifier | a strong model that did not write the plans; the owner decides |
| The brief, accepting a plan and other work, deciding on findings, questions to the learner | verifier | the main session |
| Independent review | verifier | another model family, started by `azvedi review` |

`azvedi work KIND BRIEF` starts the executor registered in `[work]` of `study.toml` for `plan`, `gap-check`, `phrase-check` and `source-search`, or names the agent of your
own harness to give the brief to; for `write` and `edit` it only names the agent. Without a registered executor go by the table.

The project's own rules say which model or agent takes each level; when they are silent, choose by the third column.

## Rules for the main session

1. **Decide who does a step before starting it.** The default is to hand it over; keep what needs your judgement, or what is
   smaller than its own brief: an edit of up to ten lines, one short lookup. A ready replacement, old text to new text,
   word for word, you make yourself, because handing it over costs more than the edit. This holds for a plain error, a number or a name;
   a new wording of a statement goes to the author ([revise.md](revise.md), step 2).
2. **Never write or rewrite a unit yourself,** nor its code or charts.
3. **Do not read whole files, books, long output or images.** Ask a worker for the conclusion with quotes and places, and
   open only the lines a decision depends on.
4. **Write a self-contained brief:** the goal, the files to read, the project's rules to follow, what counts as done, where to
   put the result. Name decisions already made. State the model or the agent; a default may inherit yours. When there is something to
   calculate, set its limits: how many repetitions, how long one run may take, and that only this unit's own charts are rebuilt.
   Write the brief to a file in one step and start the agent in the next.
5. **Take back a short report:** what was done, the real output of the checks, open questions; details go to a file.
6. **Accept cheaply:** run the checks yourself, look at the difference, test one or two numbers or quotes against the source.
   When you accept fixes, take every new number: its label must name what the code computes. Take every new quantity from a source: the text
   must say whose quantity it is, a rule's or an index's. Fixes bring errors of their own.
7. **After a rejection** give a new worker the list of defects. After two rejections go one level up.
8. **The one who wrote or fixed a unit does not review it.**
9. **After the context was compacted or the session restarted, read this page again.** This is when a session most easily
   slips back into doing everything itself.

## What a worker must not do

A worker does not judge whether a source supports a claim, accept its own work, ask the learner, sign in anywhere or drive a
browser shared with the learner. It returns the question or the list to the main session.
