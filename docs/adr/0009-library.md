# ADR 0009 — The local library

> **Status: accepted.** Design: [library.md](../design/library.md). Blocks are accepted commitments; open questions stay in the design.

Key literature is kept locally and claims are checked against it. The reference's first registry derived a book's key from
its path, so adding a file beside two others changed their keys, and sorting books into folders would break citations.

<a id="d01"></a>
### D01 — The library is an azvedi command with a thin skill

Decision-ID: DEC-0009/D01 · Code: D-LIB-HOME

- **Choice:** the catalogue is code in azvedi (`azvedi library …`); the skill only drives it and proposes metadata.
- **Alternatives rejected:** growing the script of one repository — every other project would copy it; a skill in akmon —
  akmon serves development, not study sources.
- **Consequences:** `library` commands run without a `study.toml`; the core stays stdlib-only, and files are read by an
  adapter run as a command (ADR [0005 D01](0005-packaging-attachment.md#d01)).
- **Links:** spec [R34](../specs/azvedi.spec.md).

<a id="d02"></a>
### D02 — A work has a stable key that does not depend on its path

Decision-ID: DEC-0009/D02 · Code: D-LIB-KEY

- **Choice:** the key is `<author>-<title>-<year>` in ASCII, fixed once the work is accepted; keys of an earlier registry
  stay valid as `old_keys` of the file.
- **Alternatives rejected:** freezing the path-derived keys — long, and each would keep an old folder name for ever.
- **Consequences:** files may be moved and renamed freely; a folder per book is not required.
- **Links:** spec [R34](../specs/azvedi.spec.md).

<a id="d03"></a>
### D03 — Full records for books and papers only

Decision-ID: DEC-0009/D03 · Code: D-LIB-SCOPE

- **Choice:** books and papers get authors, year, topics and a table of contents; other files get a path, a hash and a title.
- **Alternatives rejected:** full records for everything — many confirmations for files that rarely serve as a source.
- **Links:** design [library.md](../design/library.md).

<a id="d04"></a>
### D04 — One catalogue over several places

Decision-ID: DEC-0009/D04 · Code: D-LIB-PLACES (owner directive)

- **Choice:** any number of storage places are registered by name, and all of them form one local library. The catalogue
  names a file as `<place>:<path>`; the machine's own configuration maps a place to a folder.
- **Alternatives rejected:** a separate catalogue per folder — the same book would have a record in each, and a search
  would have to join them.
- **Consequences:** a copy in two places is normal; a place missing on this machine leaves its rows untouched.
- **Links:** spec [R34](../specs/azvedi.spec.md).

<a id="d05"></a>
### D05 — A paper of a project's cache can join the library and keep its citation

Decision-ID: DEC-0009/D05 · Code: D-PAPER-LIB

- **Scope:** papers a project registered with `sources add`. Books and their `lib:` keys stay as they are.
- **Premises:** the cache lies outside git on one machine, other projects do not see it and `library find` does not search it. In the reference 28 of its 59 PDFs are cited
  from two or more folders, and 14 came by hand or through the browser.
- **Choice:** (a) a command copies a chosen PDF from the project's cache into a folder of a place, adds its work as `proposed` and records the source key (`web:`, `doi:`, `arxiv:`, `ssrn:`) on the
  file. The article keeps its citation; a project without a copy of its own takes the library's file for that key. The command also lists candidates: cited from two units or more, or
  got by hand. The learner chooses and confirms the work.
- **Alternatives rejected:** (b) by hand — it works today, but nothing ties the file to the citation, so the next project fetches the paper again; (c) replacing the citation by `lib:` —
  the link to the open page is lost and a verified article loses its stamp.
- **Consequences:** the key belongs to the file, not to the work: two versions of a preprint are two files. A copy recorded in the project's manifest with another
  sha256 is never replaced silently. Pages of documentation and files of code stay in the project's cache. Built after the first release.
- **Links:** [D02](#d02); design [library.md](../design/library.md#papers-from-a-projects-cache).
