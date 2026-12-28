# Writing a study unit

For the agent or person who writes a unit. The consuming project's own rules apply on top of this text: its section
order, style and extra blocks stay. Write in the language declared in `study.toml`.

Read [content.md](content.md) too: what the text must give its reader, and what counts as a source.

The main session does not write the unit itself: [delegate.md](delegate.md) says who does what.

## Steps

1. **Create the files:** `azvedi new <unit path> --title "<title>"`. It writes `README.toml` (with an empty
   `[plan]`), `README.md` and `solution.md` and never overwrites a file.
2. **Fill `[plan]` in `README.toml` before any prose.**
   - **Two jobs, two levels.** What the unit covers and states decides the article: the outcome, the topics, the claims in words, the
     examples, the limits. A strong model writes that, as a task of its own in a clean context, from memory and without opening sources.
     A mid-level model then looks for the sources, fills in the remaining fields and writes the article.
   - **Several neighbouring units may be planned in one task.** It costs much less for each unit and shows overlaps. It also
     returns one shared page: the terms and the unit that defines each, the symbols, the borders between the units, the order of writing.
     A topic left to a neighbour is written into the neighbour's plan as well; otherwise each leaves it to the other. Such plans come out
     terse: look for topics marked `required` that say little.
   - `author_family`: the vendor of the model that writes the text, in lower case (`anthropic`, `openai`, `alibaba`),
     or `human`. Record it now: a later review is independent only if it comes from another family.
   - `outcome`: one thing the learner will explain, calculate, diagnose or decide. Two separately assessable outcomes
     are two units.
   - `prerequisites`: unit ids the explanation relies on. The article links every one of them. An
     id with no unit yet is reported as a gap, not an error.
   - `example` and `self_check`: what will be built and asked. In a survey article, one that compares
     tools or approaches and computes nothing, one line each is enough and `practice` may be empty.
   - `[[plan.claim]]`: each statement the outcome depends on, written out in `statement` as one sentence with its conditions,
     with its kind and the evidence planned for it, and the source keys it rests on in `sources`. The comments of `README.toml` list the allowed values of `kind`,
     `planned_evidence` and `section`; take a value from there.
   - **Topics, from memory.** One `[[plan.topic]]` per point the topic should cover: the questions, the
     concepts and formulas, the usual mistakes, the limits, each with the source that probably holds it in `lead`.
     Write this list before you look at any source, so that the sources found do not narrow the topic. A source named from memory
     is a lead to look up, never a citation: it may not exist or may say something else.
     `treat` says what becomes of the topic: `required`, with the ids of the claims that carry it in `claims`; `brief`, one to three sentences;
     `elsewhere`, with the unit in `unit`; `left-out`, with the reason in `why`. `check` refuses a required topic without a claim.
     It cannot see whether the claim really treats the topic: read the two side by side. A plan written earlier may keep its list `theses`.
   - **Have the plan checked for gaps before anything is written.** Adding to a finished article costs many times more. Another
     strong model than the planner's, or at least another clean context, first writes its own list of topics from the outcome alone, and only then opens the
     plan. It returns a table: the missing topic, why the outcome cannot be reached without it, the claim it proposes with its
     condition; topics marked `required` whose claims say too little; claims that are wrong or lack a condition; the hand examples
     recalculated. Several plans of a section may be checked in one task.
   - The main session decides on each row. **A gap is accepted only when the outcome cannot be reached without it.** Anything else is `brief`, goes to a
     neighbour, or is left out with the reason: the unit treats its own direction fully and readably, not everything that touches it.
   - When all units of a section are planned, and again when they are written, look at how the section is cut: [section.md](section.md).
3. **Check the topics and claims against the sources, then extend them.**
   - Open the source of each claim and find the place. When it is not there, look for another source; then narrow or drop the
     claim, or keep the statement in the text as "not verified". Model memory is never evidence.
   - Ask of each statement found in a source: **is it true in general, or only in the case the source has in view?** A right quotation
     may stand for a wrong general statement. Look for a counterexample; when there is
     one, the claim names the condition.
   - Add what the sources hold and the list lacks, when the outcome needs it, and choose the examples: from a source, or your own
     calculation run by code.
   - Bring the topics up to date with what was found: a topic whose claim was dropped gets another claim or another `treat`.
     The text is written only after that.
   - **A trial calculation made while planning is a lead too.** The article states what its own run prints. When the run contradicts
     a claim, correct the claim and say so in the text.
   - **A small difference is given with its error,** the error of the difference itself and not of each value. Below about three errors the text says
     that the two cannot be told apart here, and names no better one; a few more runs may reverse the sign.
   - **What the text calls chosen in advance** (a baseline, a limit, a setting) is chosen by someone who has not seen the results. When it was
     chosen or adjusted afterwards, the text says so.
   Look in the learner's local library first (`azvedi library find <words>`), then in the project's source copies, then on
   the network.
   A source that refuses an ordinary request is not missing: record it with `azvedi sources mark KEY --state needs-human` and
   return the list, or open it with the learner as the skill `azvedi-sources` says, before the text is written. Narrow the claim
   only after that.
   - `E1` to `E3`: a source you opened, cited next to the claim with its key and place (page, section, equation).
     `E1` is the original at its own address; `E2` is an identical copy or mirror of it, with proof that it is the
     same text; `E3` is a local copy or excerpt with its version. Look whether a copy is the work itself: a page saved from a
     publisher may hold only an announcement or an abstract.
   - `E4`: a derivation shown in the text from sourced premises.
   - `E5`: a number printed by code. Name its run in the claim (`execution`) and describe the run in `[[plan.execution]]`:
     the command, the text printed right before the number, the value as the article states it, and a tolerance.
     Arithmetic shown in full in the text is `E4` and needs no run. If the program prints tables, let it also print
     each key number on its own labelled line. Before the code exists leave `value` out; `check` reports it until it is filled in from the output.
     `azvedi check --run <unit path>` runs the command from the project root and fails when it exits non-zero, when a label is not printed, or when a number is outside its tolerance.
     Give every computed claim at least one row of its own in `expect`.
   - `E6`: agreement of independent sources, only for a definition, convention or practice.
   A claim planned at E1–E3 or E6 names its keys in `sources`, and the text refers to them by number (below).
4. **Write the article** from the plan. Put `<!-- azvedi:claim <id> -->` next to each planned claim.
   **Number the sources**, as a scientific text does, so that the reader sees what is taken from a source:
   - Right after a statement taken from a source write its number and the place in it: `[1, §12.2.4]`, `[2, p. 15]`.
     Several sources are `[1], [3]`; `[1, 3]` reads as an interval.
   - The sources part is a list numbered 1, 2, 3 …; each entry has the author, the title and the key in backticks, and
     the title links the source's address: `[Title](https://…)`. One source has one number in the article and in
     `solution.md`. No path to a copy goes in an article: azvedi finds a copy by its key (`azvedi sources open KEY`).
   - Put no number on your own reasoning, example or calculation. Number the premises it takes from a source.
   - Write a number with a place only when you opened it and found the statement there.
   - **A useful source nobody could open stays, marked.** Its entry starts with the project's label and a dash, `5. Not verified — …`,
     and says what it is needed for and what stands in the way; the text writes the label in place of the page, `[5, not verified]`.
     What is known at second hand is labelled `Indirect — …`, with the way: quoted by `[2]`, an abstract, a catalogue entry. The
     labels are `[labels]` of `study.toml`, else the language's own. Such a source supports nothing alone: a required claim needs one
     that was read. Once it is read, the page replaces the label and the number stays.
   - A new source takes the next number. When you remove one, give its number to the last entry and correct its references.
   - Suggested reading that the text does not use goes to a separate list without numbers.
   - Write an array index or a one-element list such as `[1]` as code, in backticks.
   An older article gets its numbers when it is next reworked; until then `check` prints a note.
5. **Check:** `azvedi check <unit path>` — add `--run` when the plan declares `[[plan.execution]]`; it runs them and
   compares the numbers. Fix every `ERROR`; read every `note`.
6. **Have the general phrases checked** before the first review, by a strong model that did not write the text: to think of the case
   in which a phrase fails is judgement, and in the first measurement an economical model missed many. The main session starts it: an author
   who may not start other agents says in the report that the check is still to be done. The checker goes through the article, the answer in
   `solution.md`, the `statement` of each claim in the plan and the captions and labels made by the code, and lists:
   - every statement that sounds general: "always", "never", "needs", "means", "shows", "the more … the more", a definition, a summary;
   - every piece of advice: what the learner is told to do, and what happens when they follow it to the end.

   For each it looks for a counterexample, an ordinary case first, then the ends of the range, and computes it when it has numbers. It
   returns a table with one number per thought, however many places repeat it: the places, the phrase, the counterexample or "none found" with
   the case that was tried, a possible condition. It changes nothing. The main session decides on each thought; the condition is a hint and
   not a ready text, and the fix follows step 2 of [revise.md](revise.md): remove the general part first. "None found" without a tried case
   goes back to the checker, and a row that says a statement was not checked against its source is closed only after the place is
   opened. The review stays independent and is not replaced by this.
7. **Leave the status as draft.** Only a review followed by the stamp tool changes it.
8. **After a review**, follow [revise.md](revise.md): who decides on a finding, and when to stop.

## An article that has no plan yet

An older article is planned as if it were not written, and then compared with the plan. A plan read off the article repeats
its gaps.

1. `azvedi new <unit path> --plan` puts `README.toml` with an empty `[plan]` beside the article and leaves the article as it is.
2. **An agent that has not read the article fills the plan,** by steps 2 and 3 above. Its brief gives the topic, who the article is
   for, the neighbouring units and the sources to look in, and forbids opening the article, its code and its reviews.
   The neighbours may speak about this article: give the planner an extract of them without those passages, made by another agent. To
   skip a passage one has to see it, so a request not to read it does not work.
   `author_family` is the vendor of the model that wrote the article, not of the one that plans it.
3. **Another agent compares the two** and returns a table: each topic and claim with its place in the article, "there,
   without a condition" and the condition, "missing" or "says something else"; and each statement of the article that the outcome rests on and the plan lacks.
4. **The main session decides on every row:** add it to the article, leave it out with the reason (it goes into the topic), add it
   to the plan, or correct the plan. The outcome may be narrowed, never widened to hold whatever the article says.
5. The author makes the changes, puts the claim markers and numbers the sources. `azvedi check` names every claim that still has no
   marker and every part the article lacks. From step 4 until this step is done such errors are expected: the plan already describes
   the article to come.
6. The check of general phrases (step 6 above) and a full review follow. Do this when an article is reworked or needs a stamp, not for all old articles at once.

When only the project's owner can decide something, ask as [questions.md](questions.md) says.

## What each part must do

| Part | It is done when |
|---|---|
| Outcome | A reader can tell whether they reached it. A reason why the topic matters is not an outcome. |
| Prerequisites | Everything the explanation relies on is linked, or the part says there is nothing. |
| Explanation | Terms are defined at first use; conditions, signs, units and limits stand next to the rule they change. |
| Example | Input, reasoning and result are shown, with a boundary case where a wrong conclusion is likely. |
| Practice (optional unless the project's rules require it) | Frequent questions on the topic. They stress what matters most and turn the material to another angle, which helps to remember it and to understand it more deeply. Answers may stay in the article. |
| Self-check | One task applies the idea to a changed input or a nearby case. It is not a question already answered in the practice part. An article that is itself a task or a case may point to its tests or the spoken case instead of a task with `solution.md`. |

The self-check answer goes to `solution.md`, linked from the task, so that a learner and a reviewer can try it first.
Answers to coding tasks go where the project's rules put them, each linked from its own task.
