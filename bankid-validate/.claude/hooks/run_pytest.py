"""Claude Code PostToolUse hook: run pytest after Claude edits a file in this project.

Passing runs are silent. Exit code 2 makes Claude Code show stderr to Claude, so
failures get fixed straight away; it does not undo the edit.
"""

import json
import subprocess
import sys
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
COMMAND = ["uv", "run", "--group", "dev", "pytest", "-q", "--tb=short"]
TIMEOUT = 120  # seconds; keep below the hook timeout in .claude/settings.json


def main(stdin, run=subprocess.run):
    event = json.load(stdin)
    tool_input = event.get("tool_input", {})
    edited = tool_input.get("file_path") or tool_input.get("notebook_path")
    # Joining keeps an absolute path as it is.
    if not edited or not Path(event.get("cwd", "."), edited).resolve().is_relative_to(PROJECT):
        return 0

    try:
        result = run(COMMAND, cwd=PROJECT, timeout=TIMEOUT, stdin=subprocess.DEVNULL,
                     stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                     encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        print(f"pytest timed out after {TIMEOUT}s", file=sys.stderr)
        return 2
    except OSError as error:
        print(f"Could not start pytest (is uv installed?): {error}", file=sys.stderr)
        return 2
    if result.returncode == 0:
        return 0
    print(f"pytest failed after editing {edited}:\n{result.stdout}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    for stream in (sys.stdin, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    sys.exit(main(sys.stdin))
