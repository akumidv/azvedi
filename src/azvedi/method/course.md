# A new course: from a wish to a plan that can be written

For the main session. "Course" here is a new theme of the project, or a new large section of one. The plan decides what every later article is about, and no check fails on a
topic nobody planned. So the scope is settled before any article, and no article is written in this step.

## What comes out

One page, the article of the new theme, with nothing beside it: no empty folders for units, since an empty unit looks like a started one. It holds, in the form the project's own themes have:

- **what the learner can do afterwards:** five to eight results that can be tested, not a list of topics;
- **for whom, and what is not in it;**
- **the boundary:** a table of what neighbouring themes already hold and what this course does with it: links, applies, takes over, or leaves alone;
- **the plan:** sections, and per unit its number, title, result, prerequisites and level: core, later or overview;
- **the shortest way** to the first useful result, about ten units: they are written first;
- **the running example,** when there is one, with its data, their licence, and what it does not show;
- **the basis:** for each section where its topics come from, a table of contents that was opened or memory;
- **left out,** with reasons, and the questions still open;
- **notes for the authors:** conditions, common errors and small points that belong to a unit and have no place in its line of the table, by unit number.

This page is the one place of the plan's text. Where the project keeps a common plan of all themes, that plan names the course and links here; a line written in both is
corrected in one of them.

## Steps

1. **Agree the goal with the learner** in one exchange: for whom, which results, how deep, what it is not. Offer an answer to each and ask only for what the request and the
   project do not say ([questions.md](questions.md)). The direction is bounded: the course covers it and not everything that touches it.
2. **See what is there.** An economical model lists the units, planned topics and rules of the project that touch the subject; `azvedi similar FILE --point placement` helps when the goal is
   written down in a file. For each decide: link, move or leave. Moving a unit is the owner's decision and costs links and a review.
3. **Two lists, made apart.** Two strong models, each in a clean context, get [course-list.md](briefs/course-list.md), the goal, the learner and the names of the neighbouring themes. They do
   not get your own idea of the course nor each other's list: a brief that already holds the sections gets those sections back. Prefer two vendors.
4. **Compare with tables of contents.** An economical model opens those of two or three standard texts, in the local library first (`azvedi library find`), and names every entry no list has.
   A table of contents shows what belongs to a subject, not that a statement is true.
5. **Join the lists** before the owner sees a plan: a gap found after the yes costs a second round of questions.
   Take a topic when a result of the course cannot be reached without it. A useful one is marked "later" or left out with the reason. What only one list has
   is looked at by you, one by one. When the results need more than the learner has time for, cut results, not explanations.
6. **Cut into sections and units.** One unit, one result that fits one reading with its own example and self-check. The prerequisites point to units that exist, here or in other themes, or stand
   earlier in the plan. Another strong model looks at the cut as [section.md](section.md) says.
   **Then go through the results one by one:** each is promised, in words, by the result of at least one core unit. Topics that only touch it do not count: "choose between
   two methods" is not promised by one unit about the first method and another about the second.
7. **The owner accepts** the results, the boundary, the sections and the way to begin. Show counts, the differences between the lists and what was left out, not only the finished table.
8. **Register the course** after the yes, in every place the project keeps its themes: its list of themes, its plan, the map of rules, the routes, `[plan.tracks]` of `study.toml`. A project
   whose units live elsewhere than the patterns of `[[units]]` needs a new pattern: `azvedi status` must list the new page.
9. **Open the data of the running example** before the first article: load a part and see that it holds what the units will show. A description of a data set is not the data set.
10. **Write the first units** of the shortest way as [author.md](author.md) says. After them look at the plan again, before the rest is written: the volume of a unit was a guess.

## Mistakes to expect

- A course that repeats the table of contents of one book. The order of a book serves its author; the results of the learner decide here.
- The same topic explained in two themes. One of them owns it, the other links and applies it.
- A plan of forty equal units. Without levels and a short way the learner sees nothing useful for months.
- An example that fits the first sections only. Try it on the hardest section before it is accepted.
