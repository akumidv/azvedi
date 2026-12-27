# Sources a plain request does not open — gathered with the learner

Many sites refuse an agent's request with a bot check or a sign-in. Such a source is not missing: the learner can open it.
This is the design of `azvedi sources` and the skill `azvedi-sources` (A17.4). Evidence rungs are in
[azvedi.md §8](azvedi.md); this page adds how a copy is obtained and what is known about a source that has none.

## States

| State | Meaning | Kept in |
|---|---|---|
| `untried` | cited, no copy, nobody tried | derived: no record |
| `needs-human` | a bot check or a sign-in stands before it | `access.json` |
| `paywalled` | only paid access; a browser does not help | `access.json` |
| `dead` | the address no longer serves it | `access.json` |
| `received` | a copy is registered and its sha256 matches | derived from the manifest |
| `read` | places of the copy were read, each named | `access.json`, field `read` |

`access.json` lies beside the project's source manifest (`[sources].manifest`) and is written by azvedi only. The manifest keeps
its present format, one row per copy: a consuming project may have its own tools that expect a file in every row.
A registered copy outranks a recorded obstacle. `received` is not `read`: a copy nobody read supports nothing.

## Commands

- `azvedi sources todo [UNIT...]` lists every cited key that is not `read`: state, address, the units and lines that cite it, the
  note. Books of the local library (`lib:`) with a file present and `wiki:` keys are left out. Exit code 0: it is a list, not a check.
- `azvedi sources mark KEY --state needs-human|paywalled|dead [--note TEXT]` records an obstacle; `mark KEY --read PLACE` adds a place
  that was read and needs a registered copy.
- `azvedi sources add KEY FILE [--via browser|user|excerpt] [--url URL] [--mirror URL] [--partial TEXT] [--replace]` copies the file beside the
  manifest and adds its row. `--partial` says what a fragment holds; an excerpt typed or pasted by the learner needs it,
  and so does a file of a `git:` source: its path in the repository. `--mirror` names the address the bytes came from when it is not the source's own.
  A copy with little text gets a note: it may be an announcement of the work.

## The browser

The skill uses whatever browser window the project shares with the learner; azvedi ships none and depends on none
(D-SRC-BROWSER). Without one, the learner opens the addresses and hands over files or excerpts. Only the main session
drives the browser; a worker returns the list.

## When the learner is asked

`[sources].browser` in `study.toml` names that window, for example `chrome-devtools`; empty means the project does not use one. The
order (ADR [0002 D08](../adr/0002-evidence.md#d08)): the agent first seeks a source alone — the local library, the project's copies, an open copy
of the author or publisher, an ordinary request — and records what refused it. **Before the article is written** the main session shows
the learner what is left and what each is needed for; the learner says which to open now. Pages are opened one at a time, each
announced ("source 2 of 5, looking for …"). What is put off stays in the article with the label "not verified", so it is not lost.
