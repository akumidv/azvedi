# azvedi — the study-material engine

> **Status: design stage — nothing is implemented yet.** The repository holds the design, this README and the
> development setup. The interface below is the *planned* one, taken from
> [docs/design/initial-design.md](docs/design/initial-design.md); the method it ships runs today in the author's
> private interview-preparation repository and moves here through a staged, parity-checked migration. Do not add the
> dependency to a project expecting it to work.

**azvedi** ("аз, веди", "I know" — the first letters of the Russian alphabet) is a pluggable component — a Python
**development** dependency — that helps one person build study material they can trust and keep a personal learning
track on one topic or several.

You describe the *topic* in your project: a small contract file `study.toml` plus your agent-instructions file
(`AGENTS.md`). All subject matter stays in your project. The package supplies the article rubric, evidence rules,
independent review, a `draft` / `verified` status bound to a content fingerprint, source keys with local copies,
automatic checks, charts, and a reader with spaced revision.

## What you get

- **Study articles.** Each unit has a learning outcome, an explanation with conditions, an example, and a self-check
  with an answer. Key claims link to evidence the reviewer can inspect or reproduce. An economical author drafts
  from a short brief. A separate unit has an outcome worth studying and revisiting independently.
  [Article rubric](docs/design/initial-design.md#what-a-study-article-must-deliver) · [File boundaries](docs/design/initial-design.md#article-and-file-boundaries)
- **A status you can't lie to.** A document is a draft until an independent review has been triaged; only the tool
  stamps `verified`, storing date, engine, report and a content fingerprint. A fingerprint mismatch is displayed as
  "changed after review".
- **Three reader plans plus an author plan.**
  - *study* — what to read in which order (topological by prerequisites), cut by your hours per week;
  - *revision* — what to repeat now, from the reader's state and an interval ladder;
  - *preparation by a date* — built backwards from a deadline: coverage, then oral answers, then a last week of revision;
  - *author plan* — what is still unwritten.

  Plans are produced by code only (reproducible, tested); an LLM helps with the inputs and never chooses the order or
  the dates.
- **A reader.** A small web app over your repository: topic tree → document (markdown, interactive HTML chart, code,
  picture) → a ready/to-repeat/not-done mark per subtopic → the revision queue. One browser, no external database;
  runs locally or in a container.
- **Your language.** `study.toml` picks the language of your material, plans and reader interface; the package's own
  working documents are English and live inside the package.
- **Harness neutrality.** Works with any agent harness (Claude Code, Qwen Code, Codex, …) or by hand: tools are plain
  scripts; harness folders hold only thin generated wrappers.

## How a project attaches it (planned)

```toml
# pyproject.toml — a development dependency, pinned by git tag
[dependency-groups]
dev = ["azvedi @ git+https://github.com/akumidv/azvedi@vX.Y.Z"]
```

```bash
azvedi init            # creates study.toml, a tree skeleton, the method connection
azvedi sync            # materialises the method texts and harness wrappers; never touches hand-written text
azvedi sync --check    # reports drift (for CI)
azvedi verify          # contract valid, record consistent, no drift; writes nothing
azvedi status          # draft / verified / changed-after-review, derived from fingerprints
azvedi review · stamp · restamp · ingest · migrate     # the independent-review toolchain
azvedi check · sources · charts · reader               # links, terms, source keys; charts; the reader
azvedi plan study|revise|interview|author              # the plans (§ "What you get")
```

The core imports only the standard library (Python ≥ 3.12), so `check`, `status`, `verify` and `sync` run in CI
before any extras are installed. Extras: `azvedi[charts]` (plotly, numpy, kaleido), `azvedi[reader]` (a small web
stack). All of this is design-only until the migration lands; state (review reports, claim register, source cache,
reader state) always stays in your project, never in the package.

### Minimal `study.toml`

You study one subject, no deadline, material in English — everything else takes the package defaults:

```toml
schema = 1

[goal]
kind = "learn"              # learn | revise | interview; no deadline here

[audience]
profile = "unsystematic"    # experience exists, theory has gaps (the only profile in v1)

[language]
texts = "en"                # material, plans, agent replies to you, reader interface

[layout]
unit_root = "notes"         # notes/<section>/<subtopic>/README.md

[rules]
agents = "AGENTS.md"        # own topic: an empty rules map = one theme for the whole repository
```

A richer contract (the author's own interview-preparation project) additionally sets the deadline and hours per week,
layout details, status words, evidence kinds and authority classes, source schemes and corpora, review engines and
report paths, a model-by-kind-of-work table, and the reader's interval ladder. Each fact has exactly one owner: the
theme list lives only in the rules map, not in `study.toml`.

### Skills the package ships (candidate set)

| Skill | Covers |
|---|---|
| `author` | write or update one study unit from the brief and article rubric |
| `verify` | run relevant checks and record evidence and gaps for independent review |
| `review` | run the external second opinion, triage findings, stamp |
| `plan` | build a study / revision / preparation / author plan from the tree and your state |
| `draft` | capture an idea into a holding pen, without starting a subtopic |

## What stays in your project vs what the package provides

| Area | Package | Your project |
|---|---|---|
| Method texts | English, versioned, materialised by `sync` | the managed import block only |
| Subject matter: themes, questions, formulas, data | none | all of it |
| Contract | parser, validation, defaults | `study.toml`, the rules map, per-theme rules |
| Status and stamp | fingerprint, `status`, `review`, `stamp`, progress tables | the reports, the material |
| Sources | key grammar, cache naming, checks, resolver | the manifest, private corpora registry, copy cache |
| Checks | links, terms, rule anchors, source keys, statuses | which scopes, which exceptions |
| Charts | page style, sliders, PNG export, gallery | each subtopic's chart content, palette as parameters |
| Reader and ladder | reader program, route parser, ladder logic | your `state.json`, your route list |
| Plans | the algorithms and output format | goal, deadline, pace; the tree they read |
| Harness wrappers | templates, generated by `sync` | your hand-written, topic-specific skills |

## Roadmap

M0 baseline snapshot of the reference project → M1 contract-as-data → M2 core (status/review/sources/checks, old
paths keep shims) → M3 charts + reader as extras → M4 harness wrappers → M5 `AGENTS.md` split → M6 version pin in a
release → M7 shim removal. The core preserves every already-stamped reference document's fingerprint. The manual
pilot compares author cost and review effort before the workflow defaults are finalised.
[Implementation sequence](docs/design/initial-design.md#implementation-sequence)

## Developing azvedi

azvedi itself is developed with the [akmon](https://github.com/akumidv/ai_akmon) dev layer attached as a development
dependency (mount mode `package`); see [AGENTS.md](AGENTS.md) and `_aitna/`. akmon supplies the attachment model this
package copies for its own consumers — nothing more.

## Licence

Apache-2.0.

---

# Русская версия

> **Статус: этап проектирования — ничего ещё не реализовано.** В репозитории лежат дизайн, этот README и
> настроенная среда разработки. Интерфейс ниже — *планируемый*, он взят из
> [docs/design/initial-design.md](docs/design/initial-design.md); методика уже работает в приватном репозитории
> автора по подготовке к собеседованиям и переносится сюда поэтапно, с проверкой паритета. Не добавляйте зависимость
> в проект в ожидании, что она заработает.

**azvedi** («аз, веди» — «я знаю», первые буквы русской азбуки) — подключаемый компонент, Python-**dev**-зависимость,
который одному человеку помогает собирать учебный материал, которому можно верить, и вести личный учебный трек по
одной теме или нескольким.

*Тему* вы описываете в своём проекте: небольшой файл-контракт `study.toml` плюс ваш файл правил для агентов
(`AGENTS.md`). Учебное содержание остаётся в вашем проекте. Пакет задаёт критерии статьи, правила работы со
свидетельствами, независимое ревью, статус `черновик` / `проверено` с отпечатком содержимого, ключи источников с
локальными копиями, автоматические проверки, графики и ридер с интервальным повторением.

## Что вы получаете

- **Учебные статьи.** У каждой подтемы есть учебный результат, объяснение с условиями, пример и самопроверка
  с ответом. У ключевых утверждений есть опора, которую ревьюер может изучить или воспроизвести. Недорогая модель
  пишет черновик по краткому заданию. Отдельную подтему выделяют, когда её результат стоит изучать и повторять
  самостоятельно. [Критерии статьи](docs/design/initial-design.md#what-a-study-article-must-deliver) · [Разбивка по файлам](docs/design/initial-design.md#article-and-file-boundaries)
- **Статус, которым нельзя соврать.** Документ — черновик, пока независимое ревью не разобрано; штамп `проверено`
  ставит только инструмент, сохраняя дату, движок, отчёт и отпечаток содержимого. Если отпечаток изменился,
  инструмент показывает «изменено после ревью».
- **Три читательских плана плюс план автора.**
  - *изучение* — что и в каком порядке читать (топологически по пререквизитам), нарезка по вашим часам в неделю;
  - *повторение* — что повторять сейчас, по состоянию читателя и лестнице интервалов;
  - *подготовка к дате* — строится назад от срока: покрытие, затем устные ответы, затем последняя неделя повторения;
  - *план автора* — что ещё не написано.

  Планы строит только код (воспроизводимо, покрыто тестами); LLM помогает со *входами* и никогда не выбирает порядок
  и даты.
- **Ридер.** Небольшое веб-приложение поверх вашего репозитория: дерево тем → документ (markdown, интерактивная
  HTML-график, код, картинка) → отметка «не делал / надо повторить / готов» по подтеме → очередь повторения. Нужен
  один браузер, никакой внешней БД; запускается локально или в контейнере.
- **Ваш язык.** В `study.toml` вы выбираете язык материала, планов и интерфейса ридера; собственные рабочие документы
  пакета английские и живут внутри пакета.
- **Независимость от харнесса.** Работает с любым агентским харнессом (Claude Code, Qwen Code, Codex, …) и руками без
  него: инструменты — обычные скрипты с stdout и файлами; папки харнесса содержат только тонкие сгенерированные обёртки.

## Как подключить проект (план)

```toml
# pyproject.toml — dev-зависимость, закреплённая git-тегом
[dependency-groups]
dev = ["azvedi @ git+https://github.com/akumidv/azvedi@vX.Y.Z"]
```

Команды (все — `azvedi <глагол>`): `init` — создать `study.toml`, каркас дерева и подключение метода; `sync`
(и `--check` для CI) — материализовать тексты метода и обёртки харнесса, не трогая рукописное; `verify` — сообщить о
согласованности, ничего не писать; `status`, `review`, `stamp`, `restamp`, `ingest`, `migrate` — инструмент
статуса и независимого ревью; `check`, `sources`, `charts`, `reader` — проверки, ключи источников, графики, ридер;
`plan study|revise|interview|author` — планы.

Ядро импортирует только стандартную библиотеку (Python ≥ 3.12), поэтому `check`, `status`, `verify` и `sync` работают
в CI до установки extras. Extras: `azvedi[charts]` (plotly, numpy, kaleido), `azvedi[reader]` (небольшой веб-стек).
Всё это — design-only до завершения миграции; состояние (отчёты ревью, реестр утверждений, кэш источников, состояние
читателя) всегда остаётся в вашем проекте, не в пакете.

### Минимальный `study.toml`

Одна тема, без срока, материал по-английски — остальное берётся из значений по умолчанию пакета:

```toml
schema = 1

[goal]
kind = "learn"              # learn | revise | interview; срока нет

[audience]
profile = "unsystematic"    # опыт есть, теория с пробелами (единственный профиль v1)

[language]
texts = "en"                # материал, планы, ответы агентов, интерфейс ридера

[layout]
unit_root = "notes"         # notes/<раздел>/<подтема>/README.md

[rules]
agents = "AGENTS.md"        # своя тема: пустая карта правил = одна тема на весь репозиторий
```

Более полный контракт (репозиторий подготовки самого автора) задаёт дополнительно срок и часы в неделю, детали
раскладки, слова статуса, виды свидетельств и классы авторитетности, схемы источников и корпуса, движки ревью и путь
отчётов, таблицу «вид работы → модель» и лестницу интервалов ридера. У каждого факта один владелец: список тем живёт
только в карте правил, а не в `study.toml`.

### Навыки пакета (кандидатский набор)

| Навык | О чём |
|---|---|
| `author` | написать или обновить одну подтему по краткому заданию и критериям статьи |
| `verify` | запустить нужные проверки и собрать свидетельства и пробелы для ревью |
| `review` | прогнать внешнее второе мнение, разобрать находки, поставить штамп |
| `plan` | собрать план изучения / повторения / подготовки / автора из дерева и состояния читателя |
| `draft` | поймать идею в приёмник, не начиная подтему |

## Что остаётся в проекте и что даёт пакет

| Область | Пакет | Ваш проект |
|---|---|---|
| Тексты методики | английские, версионированные, материализует `sync` | только управляемый блок-импорт |
| Содержание: темы, вопросы, формулы, данные | нет | всё |
| Контракт | разбор, валидация, значения по умолчанию | `study.toml`, карта правил, правила тем |
| Статус и штамп | отпечаток, `status`, `review`, `stamp`, таблицы прогресса | отчёты и сам материал |
| Источники | грамматика ключей, имена копий, проверки, резолв | манифест, реестр приватных корпусов, кэш |
| Проверки | ссылки, термины, якоря правил, ключи, статусы | списки областей и исключений |
| Графики | стиль страницы, слайдеры, PNG, галерея | генераторы подтем, палитра и имена как параметры |
| Ридер и лестница | программа ридера, разбор маршрутов, логика лестницы | ваш `state.json`, ваш список маршрутов |
| Планы | алгоритмы и формат вывода | цель, срок, темп; дерево, из которого строятся |
| Обёртки харнесса | шаблоны, генерирует `sync` | ваши рукописные темовые навыки |

## Дорожная карта

M0 — эталонные выводы текущего проекта → M1 — контракт как данные → M2 — ядро (status/review/sources/checks, старые
пути работают через шимы) → M3 — графики и ридер как extras → M4 — обёртки харнесса → M5 — разделение `AGENTS.md` →
M6 — закрепление версии релизом → M7 — удаление шимов. Ядро сохраняет отпечаток каждого уже штампованного
документа эталонного проекта. Ручной пилот сравнивает затраты на написание и ревью до выбора процесса по умолчанию.
[План реализации](docs/design/initial-design.md#implementation-sequence)

## Разработка azvedi

Сам azvedi разрабатывается с подключённым dev-слоем [akmon](https://github.com/akumidv/ai_akmon) (режим подключения
`package`); см. [AGENTS.md](AGENTS.md) и `_aitna/`. akmon дал только модель подключения, которую пакет копирует для
своих потребителей, — и ничего больше.

## Лицензия

Apache-2.0.
