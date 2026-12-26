"""Run one review step in the Codex CLI. Extra command-line arguments go to `codex exec`.

Standard input holds a JSON request: `prompt` (text), `copy` (folder the engine works in), `answer` (file for its last
message), `log` (file for its events), `session` (empty for a new one), `model` and `effort` (each empty when the
engine names none; they reach `codex exec` as `-m MODEL` and `--effort EFFORT`). Standard output gets
a JSON reply: `session` and `usage` with `input`, `cached` and `output` tokens. Shown capabilities: a fresh process, the
copy as working folder, a session id, usage. There is no complete log of what was read.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

_LIMIT = 1500
_LIMITS = re.compile(r"credit|usage limit|quota", re.I)
_HINT = "no report was written, the unit is unchanged, run the same command again later"


def main() -> int:
    """Run Codex read-only in the copy and report the session and its tokens."""
    request = json.load(sys.stdin)
    shared = ["--skip-git-repo-check", "--json", "-o", request["answer"], *sys.argv[1:], "-"]
    model = []
    if request.get("model"):
        model += ["-m", request["model"]]
    if request.get("effort"):
        model += ["--effort", request["effort"]]
    if request["session"]:
        command = ["codex", "exec", "resume", request["session"], "-c", 'sandbox_mode="read-only"', *model, *shared]
    else:
        command = ["codex", "exec", "-C", request["copy"], "-s", "read-only", *model, *shared]
    done = subprocess.run(
        command, input=request["prompt"], capture_output=True, text=True, cwd=request["copy"], check=False
    )
    with Path(request["log"]).open("a", encoding="utf-8") as log:
        log.write(done.stdout + done.stderr)
    if done.returncode:
        _failure(done.stdout, done.stderr)
        return done.returncode
    session, usage = request["session"], {"input": 0, "cached": 0, "output": 0}
    for line in done.stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        session = event.get("thread_id") or session
        spent = event.get("usage") if event.get("type") == "turn.completed" else None
        if spent:
            usage["input"] += spent.get("input_tokens", 0)
            usage["cached"] += spent.get("cached_input_tokens", 0)
            usage["output"] += spent.get("output_tokens", 0)
    print(json.dumps({"session": session, "usage": usage}))
    return 0


def _failure(out: str, err: str) -> None:
    """Say the engine's own reason first, whole, then what stderr holds; a spent credit gets a hint."""
    message = _event_message(out)
    if message:
        print(message, file=sys.stderr)
        if _LIMITS.search(message):
            print(_HINT, file=sys.stderr)
    tail = err or ("" if message else out)
    if tail.strip():
        print(tail[-_LIMIT:], file=sys.stderr)


def _event_message(out: str) -> str:
    """The message of the last `error` or `turn.failed` event stdout holds; "" when it holds none."""
    message = ""
    for line in out.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(event, dict) or event.get("type") not in ("error", "turn.failed"):
            continue
        error = event.get("error") or event
        message = (error if isinstance(error, str) else str(error.get("message") or "")) or message
    return message


if __name__ == "__main__":
    sys.exit(main())
