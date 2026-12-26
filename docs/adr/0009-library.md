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
