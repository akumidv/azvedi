# Measurements

What was measured about the work of models under azvedi's method, so that a choice of model or scheme rests on a record.
Rules of a record (ADR 0007 D06):

- **Every row names the exact model id, the effort and the harness with its version.** "The strong model" is not a record.
  What the harness did not report is written `not reported`, never guessed.
- A row says what the model was given (`context`), what it was asked (`pass`), the text version, the number of runs, what
  the result was counted against, and the spend. One run is one row; a repeat is another row.
- **The reference list and its bias are stated.** A list made from one model's findings favours that model.
- Limits stand next to the numbers. A difference within the spread of repeats is not a result.
- The material may belong to a consuming project: here are only unit ids, counts and spend, never its text. The findings
  themselves go back to that project, are triaged there and improve its units; a finding outside the reference list is
  triaged too, because it may be a true one.

| File | Question |
|---|---|
| [review.md](review.md) | Which model, context and effort finds which errors of a unit |
| [authoring.md](authoring.md) | What writing and fixing a unit costs, by stage and model |
| [similarity.md](similarity.md) | How often a ranking by words finds the prerequisites an article names |
