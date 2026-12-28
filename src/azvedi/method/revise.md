# After a review: fixing and stopping

A review ends with findings. Each fix brings new text, and new text brings new small findings, so the work needs a rule for
stopping.

1. **Decide on every finding** before changing the text: accept it, or reject it with a reason. The one who decides is not
   the agent that wrote the unit.
2. **Fix by narrowing.** Correct or remove what is wrong. Add a new fact only when the finding asks for it, with its source.
   **A minor finding that only a new statement would fix is deferred** by default: each new statement is reviewed again and brings
   findings of its own. Fix a minor finding when removing, narrowing or replacing words is enough, or when it is a plain error.
   **Look for the corrected statement everywhere before the next review:** the rest of the article, `solution.md`, the data file, the
   captions, labels and comments in the code. Search by its key words, not by the exact phrase: the same thought is often worded
   anew. A copy left behind costs another round.
   **For a phrase that is too general, first remove the general part.** Add a condition only when the text already proves it or an opened
   source states it: an invented condition is a new general phrase, and the next review finds it.
   **A brief for a fix says what is wrong and what shows it,** the counterexample or the place in the source, and leaves the wording to the
   author. When the main session does propose a phrase, the brief marks it "check for a counterexample", and the author looks for one before using it.
   **Say which parts may not be cut** when a brief sets a length or asks to shorten: the explanation, the example, the practice questions, the self-check. An author
   who is given only a number of words takes them from there.
3. **Have the changed phrases checked,** once, after the fixes of the full review and before its first review of changes. A strong model that wrote neither the text nor the fixes gets
   [briefs/phrase-check.md](briefs/phrase-check.md) and the difference; it looks for a counterexample to every changed statement, in the text and in the changed code. Fix what it
   finds by step 2. Later rounds go without it.
4. **Have the changes checked again.** One round is one repeated check with the fixes that follow it; a full review starts the
   count anew:
   `azvedi review <unit> --mode change` reviews only what changed since the base run or the stamp; when the reviewer
   answers that the impact is not bounded, run `--mode full`. Decisions on the earlier findings it lists go under
   their P-ids (`[[disposition]] finding = "P1"`). An earlier finding the reviewer still calls `open` needs a decision under its
   P-id too, or `stamp` refuses.
   When the main session worded a fix itself, somebody else decides on the findings about those words: another session or the owner.
5. **Stop after three rounds** (`review.max_rounds` in `study.toml`; a project may set another number). What is left then:
   - *A wrong fact, an unsupported required claim or any `blocking` finding* is never waived. Remove or narrow the statement; if
     the unit loses its outcome without it, the unit stays a draft and the owner decides ([questions.md](questions.md)).
   - *A major, not blocking finding* may be deferred from the last round on: decide `deferred` with a reason, when the line it
     names already stood in the text an earlier run reviewed. A finding about changed text is fixed.
   - *Minor findings* are deferred in the run's `result.toml`: decide `deferred` with a reason, or leave them undecided —
     `stamp` keeps them as deferred in the unit's data file. The text of the unit is not changed for them.
6. **Two rounds that bring back the same finding** mean that the approach is wrong, not the wording. Do not wait for the third:
   hand the unit to another author or a stronger model.
