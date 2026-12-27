"""Run one review step in the Codex CLI. Extra command-line arguments go to `codex exec`.

Standard input holds a JSON request: `prompt` (text), `copy` (folder the engine works in), `answer` (file for its last
message), `log` (file for its events), `session` (empty for a new one), `model` and `effort` (each empty when the
engine names none; they reach `codex exec` as `-m MODEL` and `--effort EFFORT`). Standard output gets
a JSON reply: `session` and `usage` with `input`, `cached` and `output` tokens. Shown capabilities: a fresh process, the
copy as working folder, a session id, usage. There is no complete log of what was read.

An engine it cannot reach — no program, no sign-in, a used-up limit, the network — is reported as exit status 75 with
the reason on standard error, the contract of `[work]` (ADR 0006 D06); no retry time is named, none is known for sure.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

_LIMIT = 1500
_OUT_OF_REACH = 75  # the exit status the review driver reads as "the engine could not be reached" (R46)
_LIMITS = re.compile(r"credit|usage limit|quota|rate limit|too many requests", re.I)
_SIGN_IN = re.compile(
    r"not (?:signed|logged) in|\b(?:please )?log in\b|codex login|\bunauthorized\b|invalid credentials|\b401\b", re.I
)
_NETWORK = re.compile(
    r"stream (?:disconnected|error)|connection (?:refused|closed|reset|error)|\bdns\b|\bnetwork\b|unreachable|"
    r"request timed out|error sending request",
    re.I,
)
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
    try:
        done = subprocess.run(
            command, input=request["prompt"], capture_output=True, text=True, cwd=request["copy"], check=False
        )
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return _OUT_OF_REACH
    log_file = Path(request["log"])
    earlier = log_file.read_text(encoding="utf-8") if request["session"] and log_file.is_file() else ""
    with log_file.open("a", encoding="utf-8") as log:
        log.write(done.stdout + done.stderr)
    if done.returncode:
        _failure(done.stdout, done.stderr)
        return _OUT_OF_REACH if _unreachable(done.stdout, done.stderr) else done.returncode
    session = request["session"]
    for event in _events(done.stdout):
        session = event.get("thread_id") or session
    # Codex counts a resumed session from its start, so this step is the new total less the one before it.
    total, before = _total(done.stdout), _total(earlier)
    is_running_total = all(total[name] >= before[name] for name in total)
    usage = {name: total[name] - before[name] for name in total} if is_running_total else total
    print(json.dumps({"session": session, "usage": usage}))
    return 0


def _events(text: str) -> list[dict]:
    """The JSON events among the lines."""
    events = []
    for line in text.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def _total(text: str) -> dict[str, int]:
    """The tokens the last finished turn reported."""
    spent = [event["usage"] for event in _events(text) if event.get("type") == "turn.completed" and event.get("usage")]
    last = spent[-1] if spent else {}
    names = {"input": "input_tokens", "cached": "cached_input_tokens", "output": "output_tokens"}
    return {name: last.get(field, 0) for name, field in names.items()}


def _unreachable(out: str, err: str) -> bool:
    """Whether the engine's reason says it could not be reached: no sign-in, a used-up limit or the network.

    What the patterns do not name stays an ordinary failure. The log on stderr counts only without a message of the
    engine's own: it may tell of a command that timed out, or of a retry that helped.
    """
    text = _event_message(out) or err
    return any(pattern.search(text) for pattern in (_LIMITS, _SIGN_IN, _NETWORK))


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
