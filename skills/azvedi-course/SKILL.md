---
name: azvedi-course
description: Planning a new course in this project. Use it when the learner wants a new course, theme or large section, or asks for a curriculum, a list of topics or a study programme on a subject, before any article is written.
metadata:
  owner: azvedi
---

# Plan a new course

Write `azvedi ...` commands the way this project runs azvedi (in a uv project `uv run azvedi ...`). The method is `course.md` in the folder printed by `azvedi path method`; read it before
the first step, and `delegate.md` beside it: the main session directs and accepts, others list and read. The project's own rules win over this skill, above all on where a theme lives and which
lists it is entered in.

The result is one page with the plan. No unit is written and no empty folder is made.

## Steps

1. **Goal:** agree with the learner for whom the course is, what they can do afterwards and what it leaves out.
2. **What is there:** `azvedi status`, `azvedi similar FILE --point placement` with the goal in a file and the project's plan; decide for each neighbouring topic whether to link, move or leave it.
3. **Two lists of topics** by two strong models in clean contexts, with the brief `briefs/course-list.md`. Give them the goal, not your sections.
4. **Tables of contents** of two or three standard texts, read by an economical model (`azvedi library find WORDS...` first): what does no list have?
5. **Join and cut** before the owner sees a plan: needed topics only; sections, units with one result each, prerequisites, levels, the shortest way to a first useful result. Every
   result of the course is promised by the result of a core unit. Small points become notes for the authors on the same page.
6. **Ask the owner** as `questions.md` says: the results, the boundary, the sections, what only one list had, where to begin.
7. **After the yes** write the page and enter the course in the project's lists, which link to the page and do not repeat its lines; `azvedi status` must show it.
8. **Open the data** of the running example and see that it holds what the units need.

The articles are written with the skill `azvedi-author`, the shortest way first; then look at the plan again.
