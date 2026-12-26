# Reviewing a changed unit

The unit was reviewed before, and only what changed is before you, in `changes.md`: every changed place (a hunk),
the sections and claims the change reaches (the impact set), and the earlier findings under their P-ids.

## What to do

1. **Read the changed and impacted sections and what they rest on, not the whole unit again.** The hunk's section and
   the impact set tell you where to look; the claims of the impact set are the ones the change can reach.
2. **Open the sources for the claims of the impact set only.** The other claims keep the evidence of the earlier
   review; a row for them is not expected.
3. **Answer on every hunk and every earlier finding.** A hunk is `accepted` or carries a `finding` — a finding of
   this answer or a P-id. An earlier finding is `resolved`, `open` or `obsolete` (what it speaks of is gone). No
   answer on a rejected or deferred one keeps it.
4. **Report a problem outside the changed and impacted places only if it is major.** Minor remarks on unchanged
   text are not reported in a change review; they wait for a full review. Do not invent them here.
5. **When the change reaches further than the impact set says, answer `impact_bounded = false`** — a full review is
   needed and the change run cannot stamp. It speaks of this change only: a finding about text the change did not touch is
   reported as such and does not make the impact unbounded.

In a unit with a reference answer the hunks of the answer files and all earlier findings are in `changes-answers.md`, which
comes after your own attempt. Everything else of the unit is in the copy as in a full review.
