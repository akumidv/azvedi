

<a id="d10"></a>
### D10 — A major finding misleads in what the article teaches; late ones may wait

Decision-ID: DEC-0001/D10 · Code: D-REVIEW-SEVERITY, D-REVIEW-LATE

- **Scope:** which findings stand in the way of a stamp, and when a review of one article ends.
- **Premises:** one article went through six reviews by one model with 26 major findings, and the last still found six
  ([measurements](../measurements/review.md), runs 22, 28, 38 to 41). The findings were mostly true, many of them about edge cases,
  and most of the last ones about text that earlier runs had read. "A real error or gap that misleads" has no end.
- **Choice:** D-REVIEW-SEVERITY (a): a finding is `major` when a reader who trusts the text errs in what the article teaches or in
  an ordinary task of its topic; an edge case is `minor`. A wrong fact or formula in the main case stays `blocking`. An answer
  that withholds the stamp by itself (an incomplete list of claims, an unconfirmed coverage, a `partial` row) needs
  a major or blocking finding that says why. A review names every blocking and major finding; only minor ones have a limit.
  D-REVIEW-LATE (a): from the last round on (`review.max_rounds`), the triage may defer a major, not blocking finding, with its reason, when
  the place it names already stood in the text an earlier run reviewed. A finding about changed text is fixed.
- **Alternatives rejected:** the wide meaning of major — strict, but an article with calculations may never end; fixing
  every late finding — each fix is new text with new findings (8 of 9 majors of earlier repeated reviews came from fixes).
- **Consequences:** a rare inaccuracy may stay in a verified article, recorded with its reason in the data file ([D09](#d09)) and shown to
  the next reviewer. The tool checks the round and the place; whether the case is an edge one the triage judges.
- **Reconsider if:** learners meet deferred findings as errors in ordinary tasks, or articles still do not end in three rounds.
- **Links:** [D08](#d08); spec [R6, R12, R24](../specs/azvedi.spec.md).

<a id="d11"></a>
### D11 — One data file holds the plan and the review of an article

Decision-ID: DEC-0001/D11 · Code: D-PLAN-IN-TOML

- **Scope:** where the plan of a unit (outcome, claims, runs of code) is kept. Amends [D09](#d09), which kept it in `brief.md`.
- **Premises:** `brief.md` is a TOML block in a Markdown file with nothing else in it, in all five units that have one, and
  since D09 a TOML file lies beside the article anyway.
- **Choice:** (a) the plan is the table `[plan]` of `README.toml`, with `[[plan.claim]]` and `[[plan.execution]]`; `[review]` stays the
  stamp's and stands last. The author writes `[plan]`, the tool only `[review]`, and each leaves the other's text as it is. The digest covers
  the values of `[plan]`, not its comments or layout, and nothing of `[review]`: a changed claim reopens the article, a stamp does not.
- **Alternatives rejected:** two files, `brief.toml` and `README.toml` — clear owners, but two service files per article; `brief.md`
  as it is — TOML hidden in Markdown.
- **Consequences:** `brief.md` is no longer read; the five units are converted once, while none has an azvedi stamp. An author who
  erases `[review]` leaves a status line with no record, which `check` reports. The reviewer is given `[plan]` without `[review]`.
- **Reconsider if:** agents damage `[review]` often while editing the plan.
- **Links:** design §5, §6, §8; spec [R41](../specs/azvedi.spec.md).
