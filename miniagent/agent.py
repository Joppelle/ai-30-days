"""miniagent: a framework-free agent loop on the Anthropic Python SDK."""

from __future__ import annotations

import os
import subprocess
import sys

# --- Tools -----------------------------------------------------------------
# Each tool returns a string and never raises: errors come back as "Error: ..."
# so the model can read them and recover.


def read_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except Exception as e:  # noqa: BLE001 - report any failure to the model
        return f"Error: {type(e).__name__}: {e}"


def list_dir(path: str) -> str:
    try:
        entries = sorted(os.scandir(path), key=lambda e: e.name)
    except Exception as e:  # noqa: BLE001
        return f"Error: {type(e).__name__}: {e}"
    return "\n".join(e.name + ("/" if e.is_dir() else "") for e in entries)


def run_python(code: str, timeout: int = 10) -> str:
    try:
        proc = subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=os.getcwd(),
        )
    except subprocess.TimeoutExpired:
        return f"Error: timed out after {timeout}s"
    return f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}\nexit code: {proc.returncode}"


TOOL_FUNCS = {"read_file": read_file, "list_dir": list_dir, "run_python": run_python}


def execute_tool(name: str, tool_input: dict) -> tuple[str, bool]:
    """Run a tool by name. Returns (result_text, is_error)."""
    func = TOOL_FUNCS.get(name)
    if func is None:
        return f"Error: unknown tool {name!r}", True
    try:
        result = func(**tool_input)
    except TypeError as e:
        return f"Error: bad arguments for {name}: {e}", True
    return result, result.startswith("Error:")


def _schema(props: dict, required: list[str]) -> dict:
    return {"type": "object", "properties": props, "required": required, "additionalProperties": False}


TOOLS = [
    {
        "name": "read_file",
        "description": "Read a UTF-8 text file and return its full contents.",
        "input_schema": _schema({"path": {"type": "string", "description": "File path, relative to the working directory."}}, ["path"]),
        "strict": True,
    },
    {
        "name": "list_dir",
        "description": "List the entries of a directory. Subdirectories end with '/'.",
        "input_schema": _schema({"path": {"type": "string", "description": "Directory path, e.g. '.'."}}, ["path"]),
        "strict": True,
    },
    {
        "name": "run_python",
        "description": (
            "Run Python 3 code in a fresh subprocess in the working directory (10s timeout). "
            "Only the standard library is available. Returns stdout, stderr and exit code; print what you need."
        ),
        "input_schema": _schema({"code": {"type": "string", "description": "Python source to run."}}, ["code"]),
        "strict": True,
    },
]

# --- Agent loop ------------------------------------------------------------

MODEL = "claude-opus-5-5"
MAX_ROUNDS = 20
SYSTEM = (
    "You are a small agent working in the user's current directory. Use the tools to inspect files "
    "and compute answers rather than guessing. When you have the answer, reply concisely."
)


def run_agent(question: str, client, max_rounds: int = MAX_ROUNDS, verbose: bool = False) -> str:
    messages: list[dict] = [{"role": "user", "content": question}]

    for _ in range(max_rounds):
        response = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM,
            tools=TOOLS,
            messages=messages,
            output_config={"effort": "medium"},
            # If a safety classifier declines, retry server-side on a fallback model.
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
        )
        # Append content unchanged (keeps any thinking blocks valid for later turns).
        messages.append({"role": "assistant", "content": response.content})

        if response.stop_reason == "refusal":
            return "The model declined to answer this request."

        if response.stop_reason != "tool_use":
            return "\n".join(b.text for b in response.content if b.type == "text").strip()

        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            output, is_error = execute_tool(block.name, block.input)
            if verbose:
                print(f"[tool] {block.name}({block.input}) -> {output[:200]!r}", file=sys.stderr)
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": output, "is_error": is_error})
        # All results for this turn go back in one user message.
        messages.append({"role": "user", "content": results})

    return f"Stopped: reached {max_rounds} rounds without a final answer."


def main() -> None:
    import anthropic

    if len(sys.argv) < 2:
        sys.exit('usage: python agent.py "your question"')
    print(run_agent(" ".join(sys.argv[1:]), anthropic.Anthropic(), verbose=True))


if __name__ == "__main__":
    main()
