# The local library — one catalogue over several places

Status: accepted decisions are in [ADR 0009](../adr/0009-library.md); requirements are in the
[spec](../specs/azvedi.spec.md), R34. This file owns the structure and the open questions.

## Purpose

The learner keeps books and papers in several folders: a private repository, a synced disk. Authoring and review need one
answer to "which book covers this, where is the page, and is this the same file as before". The library is **one
catalogue** over any number of **places**. Files stay where the learner keeps them; azvedi never moves, renames or deletes one.

## Records

| Record | Where | Written by | Holds |
|---|---|---|---|
| `library.toml` | a folder the learner chooses, normally a private git repository | `update` adds and refreshes rows; a human or the skill fills in titles, topics and `state` | topics, folder topics, works, files |
| `library/toc/<sha256 first 16>.tsv` | next to `library.toml` | `update` | the table of contents: page, level, heading |
| `~/.config/azvedi/library.toml` | the machine (`XDG_CONFIG_HOME`) | `library init`, `library place` | folder of the catalogue, path of each place, the `book_info` command |
| `library-stat.json` | `~/.cache/azvedi/` (`XDG_CACHE_HOME`) | `update` | size and time of each file with its sha256, so unchanged files are not read again |
| `library-text.sqlite` | `~/.cache/azvedi/` | `index` | text of the pages and its search index |
| `library-sketch.json` | `~/.cache/azvedi/` | `update` | hashes of the middle pages of each file, for the duplicate signal |

No absolute path enters the catalogue. A command to run is read from the machine's file only, never from the catalogue: a
catalogue may come from a repository somebody else wrote.

```toml
schema = 1

[topics]                       # id = label in the learner's language
options = "Опционы"

[folders]                      # "<place>:<folder>" = topics that belong there
"disk:Опционы" = ["options"]

[[work]]
key = "hull-options-futures-and-other-derivatives-2014"
state = "accepted"             # or "proposed"
kind = "book"                  # book | paper | other
title = "Options, Futures, and Other Derivatives"
authors = ["John C. Hull"]
year = 2014
edition = "9"
isbn = ["9780133456318"]
topics = ["options"]
# general = true              # optional: too general to be a source; see "Too general"

[[file]]
work = "hull-options-futures-and-other-derivatives-2014"
sha256 = "…"
bytes = 5739641
format = "pdf"
pages = 892
text = "ok"                    # ok | scan | unknown
at = ["study-trading:Option_and_futures/Books/…/Hull….pdf", "disk:Опционы/…/Hull….pdf"]
old_keys = ["option-and-futures-books-hull-options-futures-and-derivatives"]
```

A **work** is one edition in one language; formats of it (pdf, epub) are files of one work. A translation or another edition
is its own work, because page numbers and wording differ. A **file** is identified by its sha256; `at` lists every copy.
`work` and `file` are flat tables, so moving a file between works is a one-line change.

## Update after changes made by hand

The learner adds, renames and moves files with any tool, then runs `azvedi library update`. It prints what it found and
writes only with `--write`.

| Found on disk | Meaning | Effect |
|---|---|---|
| a known sha256 at a new path, the old path gone | moved or renamed | `at` changes; the key stays |
| a known sha256 at an additional path | another copy | the path is added to `at` |
| an unknown sha256 at a known path | the file was replaced | reported; the new file gets its own row under the same work, `state` returns to `proposed` |
| an unknown sha256 at a new path | a new file | a new `proposed` work |
| a listed path is gone and its sha256 is nowhere | removed | `at` becomes empty; the row stays, `check` reports it |
| the place's folder is absent or holds no book at all | the place is not available on this machine | its rows are left untouched, with a note |

`update` never changes a field a human owns (`key`, `state`, `kind`, `title`, `authors`, `year`, `edition`, `topics`) on an
`accepted` work, with the one exception of a replaced file above.

## Duplicates

Signals, measured on 356 files of the first learner:

- **same sha256** — a copy. Two copies in one place are reported as redundant; copies in different places are normal.
- **a common ISBN and similar titles** — the same edition, usually another format. An ISBN alone is not enough: books of
  one series print each other's numbers.
- **text of the middle pages at least 80% in common** — probably one text. Front pages are not used: publishers'
  boilerplate gives 30–56% between unrelated books, against 96% for a real duplicate.

Every signal but the first is a candidate for a human. azvedi deletes nothing.

## Folder hint

`[folders]` says which topics belong to a folder; any folder and any topic may be declared, also a folder that does not exist
yet. **The first topic of a work is its main one.** For a work with topics, `library hints` compares the folder each copy lies
in (the nearest declared ancestor) with the other declared folders **of the same place**. The best folder is the one that
holds the earliest topic of the work's list, then the one that shares more topics. When it beats the present folder, the
hint prints the file, the better folder and the shared topics. Counting shared topics alone was tried on 82 works and
misplaced books on valuation into the folder for Excel. A folder with no declaration, such as an inbox,
matches nothing, so its files get a hint as soon as they have topics. A topic with no folder is reported once with the
number of files: a new folder may be worth making.

A folder per book is **not** required: a key does not depend on the path, and files of one work are joined by `work`.

## Too general

`general = true` marks a work that is too general to be the source of a serious statement: it introduces a subject and names
its problems without giving a method. The learner decides, or an agent proposes it from passages it read: is performance shown
out of sample, with data, period and costs; are the limits stated; can the method be reproduced; are sources cited; does the
book sell something. The title, or how often a word occurs, is no ground.

`list` and `find` show the mark and `find` puts marked works last; `list --general` lists them; `update` never changes it. The
mark is a field, not a topic: it applies in every subject and leaves the folder hint alone. Marked books may lie in a
subfolder of their subject's folder, which needs no declaration, as the nearest declared ancestor counts. azvedi deletes none.

## Division of work

`update` and `hints` are code and cost no tokens. The skill (`method/library.md`) works on `proposed` rows: it reads
the metadata and the first pages, proposes title, authors, year, kind and topics from the declared vocabulary, and asks the learner about
duplicates and new topics. Books and papers get full rows; anything else is `kind = "other"` with a title only (D-LIB-SCOPE).

A search hit or a catalogue row is not evidence. A claim rests on a page that was read, with its locator (design §8).

## Full text

`azvedi library index` extracts the text of the listed files page by page into `~/.cache/azvedi/library-text.sqlite` (SQLite
FTS5). The text of books never enters git. A file is indexed once per sha256 and committed on its own, so an interrupted run
goes on where it stopped; `--work` and `--topic` limit it. `--again`, which needs one of the two, extracts indexed files
again; the old pages are replaced only when the new extraction succeeded. When a copy cannot be read or differs from the
catalogue, the next copy is tried.

- The machine's file names the command that prints pages (`page_text`). The standard adapter uses `pdftotext` when it is
  installed, otherwise pypdf; for EPUB and FB2 a "page" is the number of the document part, and is called a part.
- `find` adds the pages in which all words occur, best first, each with a short fragment. English words match by stem; a word
  ending in `*` matches by its beginning, which also serves inflected languages.
- `read KEY --pages 130-135` prints pages for a reader that must quote them, with the sha256 they come from.
- A file without text (`scan`, `unknown`) is counted in the summary, never skipped in silence.

## Citing a book

An article cites `lib:<key>`, or `lib:<key>@<format>` when the work has files in several formats and the place depends on it.
An old key, with its `@` suffix, stays valid. Without a format the file is chosen in the order pdf, epub, fb2, others, among
those present on the machine. The file's bytes are compared with the catalogue's sha256 before they serve as evidence.
`review` gives the reviewer the text with its page marks, as for any other copy. On a machine without a catalogue `check`
reports `lib:` keys as skipped.

## Papers from a project's cache

Not built; accepted as D-PAPER-LIB ([0009 D05](../adr/0009-library.md#d05)). The names below are a proposal until the build.

- `azvedi library adopt` in a project lists the candidates: PDFs of its manifest cited from two units or more, or got by hand; each with its key, size and the units citing it.
- `azvedi library adopt KEY --to PLACE:FOLDER` shows what it would do; `--write` copies the file, adds a `proposed` work and a `[[file]]` row with
  `source_keys = ["web:jmlr.org/…"]`. A file with the same sha256 already in the catalogue only gains the key. A taken file name is refused; nothing in the place is overwritten.
- `review`, `check` and `sources open` look for a cited key in the project's manifest first, then among `source_keys`. When the manifest records a sha256 whose file is gone, only a
  library file with that sha256 replaces it without asking; another one is named as a different version.

## Order of building

1. Catalogue, places, `update`, `check`, `duplicates`, `hints`, import of old keys.
2. Triage of the first learner's books through the skill.
3. `find` over titles, authors, topics and tables of contents, and the skill in the consuming projects.
4. `index`, `find` over full text, `read`, and `lib:` keys in `review` and `check`.
5. `adopt`: papers of a project's cache, after the first release.

## Open questions

- Sketches are made only when a file is first read: on another machine, or after the cache is deleted, `duplicates`
  says how many files it could not compare. A way to read listed files again is needed, also after a failed read.
- A new format added next to a listed work becomes its own proposed work; the skill joins them by hand.
- The last book moved out of a place reads as a copy until the place holds a book again. So an inbox is a folder of a
  place, not a place of its own.
- EPUB and FB2 have no page numbers, so they have no table of contents yet; it needs another locator.
- Text of scans (OCR) and of djvu, for which the standard adapter reports `unknown`.
