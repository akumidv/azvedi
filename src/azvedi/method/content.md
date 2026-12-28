# What a good article holds

For the author of a unit, and for the one who accepts it. [author.md](author.md) says how to write a unit step by step; this page says what
the text must give its reader. A project may add stricter rules; where they differ, the stricter one wins.

## The reader

- **Start in plain words.** Before any formula or new term, say what problem the topic solves, what goes wrong without it, and give one
  everyday example.
- **Explain a term where it first appears:** what it is, why it matters in practice, an example or an intuition. A translation or
  a cell of a table is not an explanation.
- **A worked number before the formula.** Lead the reader through a small case by hand, then generalise. Name every symbol in words
  beside the formula.
- **Explain the basics in place,** in two to five sentences, and link the unit that treats them in depth. Never leave them to a unit that is
  not written yet.
- **Connect to practice:** which decision or mistake the idea concerns, and where it stops working.
- **Say how to read** a table or a chart with data: what is shown, what to look at, what follows. Split a wide table.
- **Write for the reader, not about the writing.** Seeds, tolerances and checks go to a note on how the numbers were verified or to the code.
- **Read it once more as that reader** before handing it over: each paragraph must be clear from what stands before it or in a linked
  prerequisite.

## The statements

- **Conditions stay with the statement** when it is shortened for a summary, a table or an answer.
- **Everything agrees.** A sign, a unit, a parameter or a conclusion is the same in the formula, the code, the table, the chart and the text.
- **A check has a limit, and the text names it.** "No violation on this grid" is not "never". For a check the reader is told to make, say which error it catches and
  which it lets through, with one example of a missed one; for a statistical check also how often it misses a fault and how often it rejects what is right.
- **A recipe is tried with what the reader has.** When the reader will have estimates, the article's own test of the recipe uses estimates and not the true values of the model.
- **A number has an origin.** Computed: printed by the unit's code, or shown with its arithmetic. Observed: with its source, date and
  object. Assumed: labelled as an assumption or a scenario; one label may serve a table.
- **Code names its source.** A function that carries out a formula says beside it where the formula comes from: the key and the equation or section.
  Where sources disagree, the text says so and names both.

## What counts as a source

- Evidence: peer-reviewed papers and recognised preprints; textbooks and monographs; official documents of those who set the rule;
  the official documentation of a product about that product; code at a fixed version, for what that code does.
- A blog, a post, a forum answer, a video or a text written by a model may suggest an idea. The idea is then checked in a source of the first
  kind and cited from there.
- **One source is a spine, not the whole answer.** In a unit built around one paper, product or repository, name for each key decision what others
  do instead, from their own sources, and say when to choose which.
- Use facts, formulas and methods with a citation. Do not take over a source's wording, order, tables or examples, also not in translation. Quote
  only where the exact words matter: briefly, in quotation marks, with the place.

## Pictures

- **A still picture** for what is understood at one look: a structure, a flow, one result. **An interactive chart** when the reader has to ask "what
  happens if"; say beside it what to move and what to watch.
- An interactive page treats one idea and can be understood without the article: what it is, how to read it, the conclusion.
- The article stays useful without images: a short text sketch, or a line with the conclusion and a small table of the key numbers.
- A chart is drawn by code kept beside the unit, from the same functions that print the numbers. Look at the finished picture: labels, axes, overlaps.
  Do it in every position of its sliders: all that the caption counts must be in view.
