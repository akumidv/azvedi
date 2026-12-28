# Measurements: likeness of articles

`azvedi similar` ranks with BM25 over whole words (k1 = 1.2, b = 0.75). Measured 2026-12-28 on the reference project: 271 units, mostly in Russian. The
question was whether the ranking finds the units an article itself names as prerequisites: 101 articles, 437 links; the prerequisites paragraph and all links
were removed from the asking text. No model took part.

| Words | recall@5 / @10, % | the same with title and outcome counted three times |
|---|---|---|
| whole | 45.1 / 65.9 | 45.1 / 65.7 |
| cut to 5 letters | 43.9 / 62.2 | 43.9 / 62.2 |
| cut to 6 letters | 44.2 / 62.5 | 44.2 / 62.7 |
| cut to 7 letters | 43.9 / 63.6 | 43.7 / 63.4 |

- Whole words are not worse than cut ones, so there is no cut and no extra weight. The weight of the outcome is hardly tested: 14 units have one.
- Two of three declared prerequisites are among the first ten. That is enough for a list a person looks through, not for links made by a tool.
- A score grows with the length of the asking article: it orders the candidates of one article and is no threshold between articles.
- One question takes 1.6–1.8 s, start of the program included.
