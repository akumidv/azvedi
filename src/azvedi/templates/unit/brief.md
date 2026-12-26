# $title: brief

```toml
schema = 1
# author_family = ""  # who writes the text: the vendor of the model, or "human"
outcome = ""
prerequisites = []  # unit ids, for example "theme/questions/01_section/02_unit"
example = ""
self_check = ""
practice = []
exclusions = []

# One block per key claim; the article marks it with <!-- azvedi:claim ID -->.
# [[claim]]
# id = "early-exercise"
# kind = "definition"  # allowed: $allowed_kind
# outcome_required = true
# planned_evidence = "E1"  # allowed: $allowed_planned_evidence
# section = "explanation"  # allowed: $allowed_section
# sources = ["doi:10.1016/0304-405X(76)90024-6"]  # the keys the claim rests on; the article cites each of them

# A run that prints a number of the article; the claim names it: execution = "table".
# [[execution]]
# id = "table"
# command = "uv run python theme/questions/01_section/02_unit/module.py"
# expect = [{ label = "total =", value = 6.09, tolerance = 0.01 }]
```

## Theses

<!-- From memory, before looking at sources: one line for each point the topic should cover, with its probable source.
After checking: a claim id or section, left out and why, or not verified. -->
