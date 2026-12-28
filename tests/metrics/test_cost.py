import json

from log_lines import claude_line, qwen_answer, qwen_event

from azvedi.contract import schema


def records_of(project, capsys, *args):
    out = project.root.parent / f"records-{len(list(project.root.parent.glob('records-*')))}.jsonl"
    code, _, err = project.metrics(capsys, "cost", "--out", out, *args)
    assert code == 0, err
    return [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]


def report_of(project, capsys, *args):
    code, out, err = project.metrics(capsys, "cost", "--json", *args)
    assert code == 0, err
    return json.loads(out)


def test_adapters_share_schema(project, capsys):
    claude = project.log("c/main.jsonl", claude_line("m1", "vendor-large-5", (1, 2, 3, 4)))
    qwen = project.log("q/chats/q1.jsonl", qwen_answer("u1", (10, 2, 4)))
    found = records_of(project, capsys, "--log", f"claude={claude}", "--log", f"qwen={qwen}")
    assert [record["harness"] for record in found] == ["claude", "qwen"]
    for record in found:
        schema.validated(record, "cost-record", "record")
    shared = {"origin", "harness", "run", "session", "kind", "model", "at", "input", "cached", "output", "source"}
    assert all(shared <= set(record) for record in found)
    assert (found[0]["input"], found[0]["cached"], found[0]["cache_write"], found[0]["output"]) == (6, 2, 3, 4)
    assert (found[1]["input"], found[1]["cached"], found[1]["output"]) == (10, 4, 2)
    assert "cache_write" not in found[1]


def work_line(kind, engine, model, calls, replaced=()):
    return {
        "time": "2026-03-02T10:00:00+00:00",
        "kind": kind,
        "brief": "b.md",
        "engine": engine,
        "model": model,
        "effort": "",
        "seconds": 3.5,
        "calls": calls,
        "replaced": list(replaced),
        "outcome": "done",
    }


def call(level, engine, tokens, **extra):
    return {"level": level, "engine": engine, "input": tokens, "cached": 1, "output": 2, "source": "reported", **extra}


def test_spend_by_level_and_kind(project, capsys):
    project.work(
        work_line("source-search", "cheap", "c-1", [call("worker", "cheap", 100, rejected=1)]),
        work_line(
            "plan",
            "strong",
            "s-1",
            [call("author", "mid", 10, escalation="rejected card"), call("verifier", "strong", 30)],
            [{"engine": "mid", "model": "m-1", "reason": "out of reach"}],
        ),
    )
    found = records_of(project, capsys)
    for record in found:
        schema.validated(record, "cost-record", "record")
    by_level = {record["level"]: record for record in found}
    assert set(by_level) == {"worker", "author", "verifier"}
    assert by_level["worker"]["rejected"] == 1
    assert by_level["worker"]["kind"] == "source-search"
    assert by_level["author"]["escalation"] == "rejected card"
    assert by_level["author"]["model"] == "m-1"
    assert "seconds" not in by_level["author"]
    assert "escalation" not in by_level["verifier"]
    assert [by_level["verifier"][name] for name in ("input", "cached", "output")] == [30, 1, 2]
    rows = report_of(project, capsys)["by_level_kind"]
    assert [(row["level"], row["kind"], row["input"]) for row in rows] == [
        ("author", "plan", 10),
        ("verifier", "plan", 30),
        ("worker", "source-search", 100),
    ]


def test_claude_counts_each_answer_once(project, capsys):
    main = project.log(
        "p/s1.jsonl",
        {"type": "user", "message": {"content": "a secret question"}},
        claude_line("m1", "vendor-large-5", (1, 10, 0, 1)),
        claude_line("m1", "vendor-large-5", (1, 10, 0, 7), "2026-03-02T10:01:00.000Z"),
        claude_line("m2", "vendor-large-5", (2, 0, 5, 3), "2026-03-02T10:02:00.000Z"),
    )
    project.log("p/copy.jsonl", claude_line("m2", "vendor-large-5", (2, 0, 5, 3), "2026-03-02T10:02:00.000Z"))
    project.log("p/s1/subagents/agent-a.jsonl", claude_line("m3", "vendor-small-5", (1, 1, 1, 1)), '{"usage": cut')
    meta = {"agentType": "mechanic", "description": "d" * 200}
    (main.parent / "s1" / "subagents" / "agent-a.meta.json").write_text(json.dumps(meta), encoding="utf-8")
    report = report_of(project, capsys, "--log", f"claude={main.parent}")
    assert (report["total"]["input"], report["total"]["output"]) == (21, 11)
    assert {row["model"]: row["input"] for row in report["by_model"]} == {"vendor-large-5": 18, "vendor-small-5": 3}
    assert any("unreadable" in note for note in report["notes"])
    (sub,) = (row for row in report["top_runs"] if row["kind"] == "subagent")
    assert sub["about"] == "d" * 80
    _, out, _ = project.metrics(capsys, "cost", "--log", f"claude={main}")
    assert "secret" not in out


def test_level_comes_from_the_own_table(project, capsys):
    log = project.log(
        "p/s1.jsonl",
        claude_line("m1", "vendor-large-5", (1, 0, 0, 1)),
        claude_line("m2", "vendor-medium-5", (1, 0, 0, 1)),
        claude_line("m3", "vendor-other", (1, 0, 0, 1)),
    )
    found = records_of(project, capsys, "--log", f"claude={log}")
    assert {record["model"]: record.get("level") for record in found} == {
        "vendor-large-5": "verifier",
        "vendor-medium-5": "author",
        "vendor-other": None,
    }


def test_qwen_events_and_answers_count_each_call_once(project, capsys):
    project.log(
        "q/chats/q1.jsonl",
        qwen_answer("u1", (10, 2, 4)),
        qwen_event("r1", (10, 2, 4)),
        qwen_event("r2", (7, 1, 0), subagent_id="Explore-1", subagent_name="Explore"),
    )
    project.log("q/chats/q1.ledger.jsonl", {"v": 1})
    found = records_of(project, capsys, "--log", f"qwen={project.root.parent / 'logs' / 'q'}")
    assert [(record["run"], record["kind"], record["input"], record.get("level")) for record in found] == [
        ("Explore-1", "subagent", 7, "worker"),
        ("q1", "session", 10, "worker"),
    ]


def test_review_runs_and_their_engine_logs_count_once(project, capsys):
    project.run(1, session="q1", calls=[(100, 80, 5), (200, 100, 6)])
    log = project.log("q/chats/q1.jsonl", qwen_answer("u1", (10, 2, 4)))
    report = report_of(project, capsys, "--log", f"qwen={log}")
    assert (report["total"]["input"], report["total"]["cached"], report["total"]["output"]) == (300, 180, 11)
    assert report["top_runs"][0]["about"] == "knots/bowline"
    assert any("left out" in note for note in report["notes"])


def test_since_leaves_out_what_is_older_or_undated(project, capsys):
    project.run(1, calls=[(100, 80, 5)])
    project.work(work_line("plan", "strong", "s-1", [call("verifier", "strong", 30)]))
    log = project.log(
        "p/s1.jsonl",
        claude_line("m1", "vendor-large-5", (1, 0, 0, 1), "2026-03-01T10:00:00.000Z"),
        claude_line("m2", "vendor-large-5", (2, 0, 0, 1), "2026-03-03T10:00:00.000Z"),
    )
    report = report_of(project, capsys, "--since", "2026-03-02", "--log", f"claude={log}")
    assert report["total"]["input"] == 32
    assert any("no date" in note for note in report["notes"])


def test_since_keeps_the_dated_review_runs(project, capsys):
    project.run(1, calls=[(100, 80, 5)])
    project.run(2, calls=[(10, 0, 1)], at="2026-03-01T23:59:59Z")
    project.run(3, calls=[(20, 0, 1)], at="2026-03-02T00:00:00Z")
    report = report_of(project, capsys, "--since", "2026-03-02")
    assert report["total"]["input"] == 20
    assert report["failed_runs"] == 0
    assert any(note.startswith("1 records") for note in report["notes"])
    assert {record["run"]: record.get("at") for record in records_of(project, capsys)} == {
        "knots_bowline-1": None,
        "knots_bowline-2": "2026-03-01T23:59:59Z",
        "knots_bowline-3": "2026-03-02T00:00:00Z",
    }


def test_top_runs_keep_a_stable_order(project, capsys):
    lines = [claude_line("m", "vendor-large-5", (1, 0, 0, 1))]
    for number in range(12):
        lines[0]["message"]["id"] = f"m{number}"
        project.log(f"p/s{number:02}.jsonl", lines[0])
    top = report_of(project, capsys, "--log", f"claude={project.root.parent / 'logs' / 'p'}")["top_runs"]
    assert [row["run"] for row in top] == [f"s{number:02}" for number in range(10)]


def test_empty_project(project, capsys):
    code, out, _ = project.metrics(capsys, "cost")
    assert code == 0
    assert out.startswith("cost: 0 records")


def test_refusals(project, capsys):
    empty = project.root.parent / "empty"
    empty.mkdir()
    garbage = project.log("g/x.jsonl", "not json")
    taken = project.log("g/taken.jsonl")
    for args in (
        ["--log", f"claude={empty}"],
        ["--log", f"claude={empty / 'none'}"],
        ["--log", f"other={empty}"],
        ["--log", f"claude={garbage}"],
        ["--since", "yesterday"],
        ["--out", taken],
    ):
        code, _, err = project.metrics(capsys, "cost", *args)
        assert code == 2, args
        assert err.startswith("azvedi: "), args


def test_broken_work_record_names_its_line(project, capsys):
    project.work(work_line("plan", "a", "b", []), {"kind": "plan"})
    code, _, err = project.metrics(capsys, "cost")
    assert code == 2
    assert "work.jsonl:2" in err
