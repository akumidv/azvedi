# azvedi — the study-material engine

> **Status: early — writing works (`azvedi new`, `check`, `status`); `init` and `sync` write only the first contract and
> the skill stubs.** The repository holds the design, this README and the development setup. The interface below is the *planned* one, taken from
> [docs/design/azvedi.md](docs/design/azvedi.md); the method it ships runs today in the author's
> private exam-preparation repository and moves here through a staged, parity-checked migration. Do not add the
> dependency to a project expecting it to work.

**azvedi** is a Python development dependency for turning a personal learning goal into a study plan and
building the material to follow it. Use it for self-directed study, exam or interview preparation, or entry
into a new field. Each unit teaches something you can demonstrate. The plan uses prerequisites, available
time and your progress to schedule study, practice and revision.

Large language models can draft explanations, examples and illustrations across technical and nontechnical
subjects. Short briefs grounded in sources and independent review in a fresh context help catch errors from
context drift and unreliable model recall. Each verification stamp binds to the reviewed revision and its
evidence. The workflow aims to reduce token use across drafting, illustration and verification by reusing
evidence, automating mechanical checks and limiting re-review to changes whose impact can be established.
The pilot will measure savings against the same acceptance criteria. [Learning method](docs/design/learning-method.md)

You describe the *topic* in your project: a small contract file `study.toml` plus your agent-instructions file
(`AGENTS.md`). All subject matter stays in your project. The package supplies the article rubric, evidence rules,
independent review, a `draft` / `verified` status bound to a content digest, source keys with local copies,
automatic checks, charts, and a reader with spaced revision.

## What you get

- **Study articles.** Each unit has a learning outcome, an explanation with conditions, an example, and a self-check
  with an answer. Models draft from short briefs anchored in inspectable evidence and work in fresh contexts
  for independent review. Illustrations range from annotated excerpts and timelines to reproducible charts.
  The method measures effort through acceptance, including review and rework.
  [Learning method](docs/design/learning-method.md)
  [Article rubric](docs/design/azvedi.md#5-contract-and-the-study-unit) ·
  [File boundaries](docs/design/azvedi.md#5-contract-and-the-study-unit)
- **A status you can't lie to.** A document is a draft until an independent review has been triaged; only the tool
  stamps `verified`, storing date, engine, report and a content digest. The status cannot be hand-written, and drift
  is derived, never typed. Derived states show what moved since the stamp: `changed-after-review` (the digest
  differs), `evidence-changed` (a bound source copy changed) and `evidence-stale` (a declared refresh cadence elapsed
  without a refresh).
- **Three reader plans plus an author plan.**
  - *study* — what to read in which order (topological by prerequisites);
  - *revision* — what to repeat now, from the reader's state and an interval ladder;
  - *by-date* — fit first study, revision and goal-specific practice into one weekly budget of your hours, with
    uncovered outcomes visible;
  - *author* — what is still unwritten.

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
azvedi init                # creates study.toml if absent, the method connection and the record
azvedi sync                # materialises the method texts, the import block and harness wrappers; never touches hand-written text
azvedi sync --check        # reports drift, writes nothing (CI: azvedi sync && azvedi sync --check)
azvedi path [method]       # prints the folder that holds skills/, or the method texts
azvedi verify              # contract valid, record consistent, no drift; writes nothing
azvedi update [--ref]      # moves the uv pin to a release, then init, sync --check, verify; never writes study.toml or commits
azvedi migrate [--apply]   # contract migration: prints the diff; --apply writes study.toml
azvedi status [--json]     # draft / verified and the derived states, from digests; --json prints one document; writes nothing
azvedi review · stamp · restamp · pack · cards               # the independent-review toolchain
azvedi check · sources [refresh] · coverage · graph · metrics  # checks, source keys, scope coverage, graph, measurements
azvedi similar UNIT        # like units, sections for a draft, candidate prerequisites: proposals only, writes nothing
azvedi charts · reader                                       # the extras
azvedi plan study|revision|author|by-date                    # study order, due revision, what to write, weeks to a date
```

The core imports only the standard library (Python ≥ 3.12), so `check`, `status`, `verify` and `sync` run in CI
before any extras are installed. Extras: `azvedi[charts]` (plotly, numpy, kaleido), `azvedi[reader]` (a small web
stack).

`azvedi reader` (built, needs `azvedi[reader]`) serves the units, their articles, code and HTML charts to a browser
at `http://127.0.0.1:8000`; it writes nothing and needs no network. To reach it under another name or address, set
`--host` and `--allow-host`; it has no password, so do that only on a network you trust.

All of this is design-only until the migration lands; state (review reports, claim register, source cache,
reader state) always stays in your project, never in the package.

### Minimal `study.toml`

You study one subject, no deadline, material in English — everything else takes the package defaults:

```toml
schema = 1

[goal]
kind = "learn"              # learn | exam | interview | field-entry; no deadline here

[audience]
profile = "unsystematic"    # experience exists, theory has gaps (the only profile in v1)

[language]
texts = "en"                # material, plans, agent replies to you, reader interface

[[layout.units]]
pattern = "notes/*/*"       # each match is a unit folder: notes/<section>/<unit>/README.md
kind = "unit"               # unit | section | theme

[rules]
agents = "AGENTS.md"        # own topic: an empty rules map = one theme for the whole repository
```

A richer contract (a reference exam-preparation project) additionally sets the deadline and the weekly hours for the
`by-date` plan, more unit patterns and exclusions, status words, evidence kinds and authority classes, source schemes
and corpora, review engines and report paths, a model-by-kind-of-work table, and the interval ladder. Each fact has exactly one owner: the
theme list lives only in the rules map, not in `study.toml`.

### Skills the package ships (candidate set)

| Skill | Covers |
|---|---|
| `scope` | propose a theme outline and a unit skeleton, checked against source coverage |
| `author` | write or update one study unit from the brief and article rubric |
| `verify` | run relevant checks and record evidence and gaps for independent review |
| `review` | run the external second opinion, triage findings, stamp |
| `plan` | build a study / revision / by-date / author plan from the tree and your state |
| `capture` | capture an idea into a holding pen with a placement proposal, without starting a unit |

## What stays in your project vs what the package provides

| Area | Package | Your project |
|---|---|---|
| Method texts | English, versioned, materialised by `sync` | the managed import block only |
| Subject matter: themes, questions, formulas, data | none | all of it |
| Contract | parser, validation, defaults | `study.toml`, the rules map, per-theme rules |
| Status and stamp | digest, `status`, `review`, `stamp`, progress tables | the reports, the material |
| Sources | key grammar, cache naming, checks, resolver | the manifest, private corpora registry, copy cache |
| Checks | links, terms, rule anchors, source keys, statuses | which scopes, which exceptions |
| Charts | page style, sliders, PNG export, gallery | each subtopic's chart content, palette as parameters |
| Plans and reader | route parser, interval ladder, plan algorithms (`plan/`); the reader program (extra) | your learner state, your tracks and routes |
| Plans | the algorithms and output format | goal, deadline, pace; the tree they read |
| Harness wrappers | templates, generated by `sync` | your hand-written, topic-specific skills |

## Roadmap

Baseline snapshot of the reference project → contract-as-data → core in use through shims (status, review, sources,
checks) → first stamps → plans → harness wrappers and the `AGENTS.md` split → reader and charts as extras → version
pin → shim removal. The reference has no stamped unit yet, so the new digest replaces its fingerprint before the first
stamp. Mechanical reading, source search and quote extraction run on economical models and are verified by tools; a
strong model spends tokens only on judgement. The pilot compares author cost and review effort before the workflow
defaults are finalised. [Applying it to the reference](docs/design/azvedi.md#15-applying-it-to-the-reference-project) ·
[Token economy](docs/design/azvedi.md#16-token-economy--a-verifier-orchestrates-workers-execute)

## Developing azvedi

azvedi itself is developed with the [akmon](https://github.com/akumidv/ai_akmon) dev layer attached as a development
dependency (mount mode `package`); see [AGENTS.md](AGENTS.md) and `_aitna/`. akmon supplies the attachment model this
package copies for its own consumers — nothing more.

## Licence

Apache-2.0.

---

# Русская версия

> **Статус: ранняя версия — работает написание (`azvedi new`, `check`, `status`); `init` и `sync` пока создают только
> первый контракт и заглушки навыков.** В репозитории лежат дизайн, этот README и настроенная среда разработки. Интерфейс ниже — *планируемый*, он взят из
> [docs/design/azvedi.md](docs/design/azvedi.md); методика уже работает в приватном репозитории
> автора по подготовке к экзаменам и переносится сюда поэтапно, с проверкой паритета. Не добавляйте зависимость
> в проект в ожидании, что она заработает.

**azvedi** — Python-зависимость для разработки личного учебного плана и подготовки материалов к нему.
Подходит для самостоятельного изучения, подготовки к экзамену или собеседованию и освоения новой предметной
области. У каждой учебной единицы есть результат, который можно продемонстрировать. План распределяет
изучение, практику и повторение с учётом пререквизитов, доступного времени и вашего прогресса.

Большие языковые модели готовят объяснения, примеры и иллюстрации для технических и нетехнических тем.
Краткое задание с источниками и независимое ревью в свежем контексте помогают обнаружить ошибки из-за дрейфа
контекста и галлюцинаций модели. Штамп привязан к проверенной редакции и доказательствам, которые изучил ревьюер.
Чтобы снизить расход токенов на написание, иллюстрации и проверку, метод предлагает повторно использовать
доказательства, автоматизировать механические проверки и перепроверять только правки с установленной областью
влияния. Экономию предстоит измерить в пилоте при одинаковых критериях приёмки. [Метод обучения](docs/design/learning-method.md)

*Тему* вы описываете в своём проекте: небольшой файл-контракт `study.toml` плюс ваш файл правил для агентов
(`AGENTS.md`). Учебное содержание остаётся в вашем проекте. Пакет задаёт критерии статьи, правила работы со
свидетельствами, независимое ревью, статус `черновик` / `проверено` с дайджестом содержимого, ключи источников с
локальными копиями, автоматические проверки, графики и ридер с интервальным повторением.

## Что вы получаете

- **Учебные статьи.** У каждой подтемы есть учебный результат, объяснение с условиями, пример и самопроверка
  с ответом. Модели пишут по краткому заданию с проверяемыми источниками. Независимый ревьюер работает в свежем
  контексте. Подход поддерживает аннотированные фрагменты, хронологии, схемы и воспроизводимые графики. Затраты
  оцениваются до принятия материала с учётом ревью и переделок. [Метод обучения](docs/design/learning-method.md) ·
  [Критерии статьи](docs/design/azvedi.md#5-contract-and-the-study-unit)
- **Статус, которым нельзя соврать.** Документ — черновик, пока независимое ревью не разобрано; штамп `проверено`
  ставит только инструмент, сохраняя дату, движок, отчёт и дайджест содержимого. Статус нельзя вписать руками, а
  дрейф выводится инструментом, его никто не набирает. Производные состояния показывают, что сдвинулось после
  штампа: `changed-after-review` (дайджест отличается), `evidence-changed` (изменилась привязанная копия источника)
  и `evidence-stale` (объявленный срок обновления истёк без обновления).
- **Три читательских плана плюс план автора.**
  - *изучение* (`study`) — что и в каком порядке читать (топологически по пререквизитам);
  - *повторение* (`revision`) — что повторять сейчас, по состоянию читателя и лестнице интервалов;
  - *к дате* (`by-date`) — распределяет недельный бюджет ваших часов между изучением, повторением и практикой под
    выбранную цель, показывает, какие результаты не помещаются в срок;
  - *план автора* (`author`) — что ещё не написано.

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

Команды (все — `azvedi <глагол>`): `init` — создать `study.toml`, если его нет, подключение метода и запись о
подключении; `sync` — материализовать тексты метода, блок-импорт и обёртки харнесса, не трогая рукописное;
`sync --check` — сообщить о расхождениях, ничего не писать (CI: `azvedi sync && azvedi sync --check`); `path [method]` — папка с
`skills/` или с текстами метода; `verify` —
сообщить о согласованности, ничего не писать; `update [--ref]` — перевести закрепление uv на выпуск и выполнить `init`,
`sync --check`, `verify`, не трогая `study.toml` и ничего не коммитя; `migrate [--apply]` — миграция контракта: показать
diff, с `--apply` записать `study.toml`; `status` — статусы и производные состояния по дайджестам, ничего не
писать; `review`, `stamp`, `restamp`, `pack`, `cards` — инструмент независимого ревью; `check`, `sources [refresh]`,
`coverage`, `graph`, `metrics` — проверки, ключи источников, покрытие темы, граф, измерения; `similar` — похожие статьи, раздел для
черновика, возможные пререквизиты (только предложения); `charts`, `reader` —
extras; `plan study|revision|by-date|author` — планы.

Ядро импортирует только стандартную библиотеку (Python ≥ 3.12), поэтому `check`, `status`, `verify` и `sync` работают
в CI до установки extras. Extras: `azvedi[charts]` (plotly, numpy, kaleido), `azvedi[reader]` (небольшой веб-стек).

`azvedi reader` (собран, нужен `azvedi[reader]`) показывает в браузере подтемы, их статьи, код и HTML-графики по адресу
`http://127.0.0.1:8000`; ничего не пишет и не требует сети. Чтобы открыть его по другому имени или адресу, задайте
`--host` и `--allow-host`; пароля нет, поэтому делайте это только в доверенной сети.

Всё это — design-only до завершения миграции; состояние (отчёты ревью, реестр утверждений, кэш источников, состояние
читателя) всегда остаётся в вашем проекте, не в пакете.

### Минимальный `study.toml`

Одна тема, без срока, материал по-английски — остальное берётся из значений по умолчанию пакета:

```toml
schema = 1

[goal]
kind = "learn"              # learn | exam | interview | field-entry; срока нет

[audience]
profile = "unsystematic"    # опыт есть, теория с пробелами (единственный профиль v1)

[language]
texts = "en"                # материал, планы, ответы агентов, интерфейс ридера

[[layout.units]]
pattern = "notes/*/*"       # каждое совпадение — папка единицы: notes/<раздел>/<единица>/README.md
kind = "unit"               # unit | section | theme

[rules]
agents = "AGENTS.md"        # своя тема: пустая карта правил = одна тема на весь репозиторий
```

Более полный контракт (эталонный проект подготовки к экзаменам) задаёт дополнительно срок и часы в неделю для плана
`by-date`, другие шаблоны единиц и исключения, слова статуса, виды свидетельств и классы авторитетности, схемы
источников и корпуса, движки ревью и путь отчётов, таблицу «вид работы → модель» и лестницу интервалов. У каждого факта один владелец: список тем живёт
только в карте правил, а не в `study.toml`.

### Навыки пакета (кандидатский набор)

| Навык | О чём |
|---|---|
| `scope` | предложить план темы и каркас единицы, сверив их с покрытием источников |
| `author` | написать или обновить одну подтему по краткому заданию и критериям статьи |
| `verify` | запустить нужные проверки и собрать свидетельства и пробелы для ревью |
| `review` | прогнать внешнее второе мнение, разобрать находки, поставить штамп |
| `plan` | собрать план изучения / повторения / к дате / автора из дерева и состояния читателя |
| `capture` | поймать идею в приёмник с предложением, куда её поместить, не начиная единицу |

## Что остаётся в проекте и что даёт пакет

| Область | Пакет | Ваш проект |
|---|---|---|
| Тексты методики | английские, версионированные, материализует `sync` | только управляемый блок-импорт |
| Содержание: темы, вопросы, формулы, данные | нет | всё |
| Контракт | разбор, валидация, значения по умолчанию | `study.toml`, карта правил, правила тем |
| Статус и штамп | дайджест, `status`, `review`, `stamp`, таблицы прогресса | отчёты и сам материал |
| Источники | грамматика ключей, имена копий, проверки, резолв | манифест, реестр приватных корпусов, кэш |
| Проверки | ссылки, термины, якоря правил, ключи, статусы | списки областей и исключений |
| Графики | стиль страницы, слайдеры, PNG, галерея | генераторы подтем, палитра и имена как параметры |
| Планы и ридер | разбор маршрутов, лестница интервалов, алгоритмы планов (`plan/`); программа ридера (extra) | ваше состояние ученика, ваши треки и маршруты |
| Планы | алгоритмы и формат вывода | цель, срок, темп; дерево, из которого строятся |
| Обёртки харнесса | шаблоны, генерирует `sync` | ваши рукописные темовые навыки |

## Дорожная карта

Эталонные выводы текущего проекта → контракт как данные → ядро в работе через шимы (status, review, sources,
checks) → первые штампы → планы → обёртки харнесса и разделение `AGENTS.md` → ридер и графики как extras →
закрепление версии → удаление шимов. Штампованных модулей в эталоне пока нет, поэтому новый дайджест заменяет
старый отпечаток до первого штампа. Механическое чтение, поиск источников и извлечение цитат выполняют экономичные модели под
проверкой инструментов; сильная модель тратит токены только на суждения. Пилот сравнивает затраты на написание и
ревью до выбора процесса по умолчанию. [Применение к эталону](docs/design/azvedi.md#15-applying-it-to-the-reference-project) ·
[Экономия токенов](docs/design/azvedi.md#16-token-economy--a-verifier-orchestrates-workers-execute)

## Разработка azvedi

Сам azvedi разрабатывается с подключённым dev-слоем [akmon](https://github.com/akumidv/ai_akmon) (режим подключения
`package`); см. [AGENTS.md](AGENTS.md) и `_aitna/`. akmon дал только модель подключения, которую пакет копирует для
своих потребителей, — и ничего больше.

## Лицензия

Apache-2.0.
