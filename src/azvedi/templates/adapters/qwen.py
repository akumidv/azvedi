"""Run one step in Qwen Code. Extra command-line arguments go to `qwen`.

Standard input holds a JSON request: `prompt` (text), `copy` (folder the engine works in), `answer` (file for its last
message), `log` (file for its output), `session` (empty for a new one), `model` and `effort`. Standard output gets a
JSON reply: `session` and `usage` with `input`, `cached` and `output` tokens. The command is
`qwen -o json --approval-mode default --safe-mode [-m MODEL] [-r SESSION]`, the prompt on standard input. Qwen Code
takes no effort: a request that names one ends with exit status 2.

There is no OS sandbox. In the `default` approval mode without a terminal, tools that need approval (edits, shell
commands) are refused, but nothing stops reading outside the copy.

An engine it cannot reach — no program, no sign-in, a used-up limit, the network — is reported as exit status 75 with
the reason on standard error, the contract of `[work]` (ADR 0006 D06); no retry time is named, none is known for sure.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

_LIMIT = 1500
_OUT_OF_REACH = 75  # the exit status azvedi reads as "the engine could not be reached"
_UNREACHABLE = re.compile(
    r"usage limit|quota|rate limit|too many requests|insufficient (?:balance|credit)|\b429\b|"
    r"not (?:signed|logged) in|\b(?:please )?log in\b|\bunauthorized\b|invalid (?:credentials|api key|access token)|"
    r"\b401\b|no auth|auth(?:entication)? (?:type|method) (?:is )?not|"
    r"connection (?:refused|closed|reset|error)|\bdns\b|\bnetwork\b|unreachable|fetch failed|request timed out",
    re.I,
)


def main() -> int:
    """Run Qwen Code in the copy and report the session and its tokens."""
    request = json.load(sys.stdin)
    if request.get("effort"):
        print("Qwen Code takes no effort: remove `effort` from the engine and its entries", file=sys.stderr)
        return 2
    command = ["qwen", "-o", "json", "--approval-mode", "default", "--safe-mode"]
    if request.get("model"):
        command += ["-m", request["model"]]
    if request["session"]:
        command += ["-r", request["session"]]
    command += sys.argv[1:]
    try:
        done = subprocess.run(
            command, input=request["prompt"], capture_output=True, text=True, cwd=request["copy"], check=False
        )
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return _OUT_OF_REACH
    with Path(request["log"]).open("a", encoding="utf-8") as log:
        log.write(done.stdout + done.stderr)
    result = _result(done.stdout)
    if done.returncode or result is None or result.get("is_error"):
        return _failure(done, result)
    Path(request["answer"]).write_text(str(result.get("result") or ""), encoding="utf-8")
    reply = {"session": result.get("session_id") or request["session"]}
    if usage := result.get("usage"):
        names = {"input": "input_tokens", "cached": "cache_read_input_tokens", "output": "output_tokens"}
        reply["usage"] = {name: usage.get(field, 0) for name, field in names.items()}
    print(json.dumps(reply))
    return 0


def _events(text: str) -> list[dict]:
    """The events of the output: one JSON array, or JSON lines."""
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError:
        parsed = []
        for line in text.splitlines():
            try:
                parsed.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    events = parsed if isinstance(parsed, list) else [parsed]
    return [event for event in events if isinstance(event, dict)]


def _result(text: str) -> dict | None:
    """The last event of type `result`; None when the output holds none."""
    results = [event for event in _events(text) if event.get("type") == "result"]
    return results[-1] if results else None


def _failure(done: subprocess.CompletedProcess, result: dict | None) -> int:
    """Say the engine's own reason first, then what stderr holds; return the exit status that names its kind."""
    message = ""
    if result and result.get("is_error"):
        error = result.get("error") or result.get("result") or ""
        message = str(error.get("message") or "") if isinstance(error, dict) else str(error)
    if message:
        print(message, file=sys.stderr)
    tail = done.stderr or ("" if message else done.stdout)
    if tail.strip():
        print(tail[-_LIMIT:], file=sys.stderr)
    if not message and result is None and not done.returncode:
        print("qwen printed no result event", file=sys.stderr)
    if _UNREACHABLE.search(message or done.stderr):
        return _OUT_OF_REACH
    return done.returncode or 1


if __name__ == "__main__":
    sys.exit(main())
