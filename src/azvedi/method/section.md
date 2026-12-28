# Looking at a section as a whole

For the main session. How a topic was cut into units was an assumption about how much each would hold. Planning and writing show where it was wrong, and one unit
alone does not show where its surplus could go. So the section is looked at whole, twice:

- **when its units are planned,** after the check for gaps and before the texts are written: moving a topic costs a line then;
- **when its units are written:** what grew, what is told twice, what a reader still cannot find.

A new course or theme is planned as [course.md](course.md) says, before any of this.

An old section is looked at when its turn comes, not all of them at once. `azvedi check` prints a note for an article longer than `[check].max_words` of `study.toml`. It is a reason
to look and not an error: a long article that reads well may stay.

## The task

A strong model that did not write the plans gets the direction of the section, the plans (`README.toml`) and, in the second round, the lengths and headings of the
articles. It opens an article only where the headings leave a doubt. It returns one table: the unit or topic | what is wrong | the proposal | what it costs: links, prerequisites, a review
done again. The proposals, the cheapest first:

1. **Shorten:** repeated explanations, side topics, tables nobody needs for the outcome.
2. **Move** a topic to the neighbour whose outcome needs it, and link it.
3. **Split** a unit that holds two outcomes, each with its own example and self-check. Length alone does not split a unit: two halves that are only understood together stay one.
4. **Merge** units that cannot be understood apart.
5. **Add** a unit only for a topic that an outcome of this section needs and no unit holds.

## The bound

The section covers its own direction, not everything that touches it. A topic outside goes to the section that owns it, or is left out with the reason. An article may be somewhat longer
when that makes it right and readable. When each round adds units, the direction is not clear: ask the owner to state it, and do not add more.

The owner of the project decides on every split, merge, move of a unit and new unit; ask as [questions.md](questions.md) says. After a move the old path goes into `[aliases]` of
`study.toml`. A changed article that was verified needs a review again.
