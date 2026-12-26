"""Run one review step in the Codex CLI. Extra command-line arguments go to `codex exec`.

Standard input holds a JSON request: `prompt` (text), `copy` (folder the engine works in), `answer` (file for its last
message), `log` (file for its events), `session` (empty for a new one). Standard output gets a JSON reply: `session` and
`usage` with `input`, `cached` and `output` tokens. Shown capabilities: a fresh process, the copy as working folder, a
session id, usage. There is no complete log of what was read.
"""

import json
import subprocess
import sys
from pathlib import Path


def main() -> int:
    """Run Codex read-only in the copy and report the session and its tokens."""
    request = json.load(sys.stdin)
    shared = ["--skip-git-repo-check", "--json", "-o", request["answer"], *sys.argv[1:], "-"]
    if request["session"]:
        command = ["codex", "exec", "resume", request["session"], "-c", 'sandbox_mode="read-only"', *shared]
    else:
        command = ["codex", "exec", "-C", request["copy"], "-s", "read-only", *shared]
    done = subprocess.run(
        command, input=request["prompt"], capture_output=True, text=True, cwd=request["copy"], check=False
    )
    with Path(request["log"]).open("a", encoding="utf-8") as log:
        log.write(done.stdout + done.stderr)
    if done.returncode:
        print((done.stderr or done.stdout)[-1500:], file=sys.stderr)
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


if __name__ == "__main__":
    sys.exit(main())
