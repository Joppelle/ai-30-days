"""miniagent: a framework-free agent loop on the Anthropic Python SDK."""

from __future__ import annotations

import os
import subprocess
import sys
from datetime import datetime

# --- Tools -----------------------------------------------------------------
# Each tool returns a string and never raises: errors come back as "Error: ..."
# so the model can read them and recover.


def read_file(path: str) -> str:
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except Exception as e:  # noqa: BLE001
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


NOTES_FILE = "notes.md"


def write_note(content: str) -> str:
    try:
        ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(NOTES_FILE, "a", encoding="utf-8") as f:
            f.write(f"\n## {ts}\n\n{content}\n")
        return f"Note saved to {NOTES_FILE}."
    except Exception as e:  # noqa: BLE001
        return f"Error: {type(e).__name__}: {e}"


def read_notes() -> str:
    try:
        with open(NOTES_FILE, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return "(no notes yet)"
    except Exception as e:  # noqa: BLE001
        return f"Error: {type(e).__name__}: {e}"


TOOL_FUNCS = {
    "read_file": read_file,
    "list_dir": list_dir,
    "run_python": run_python,
    "write_note": write_note,
    "read_notes": read_notes,
}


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
    {
        "name": "write_note",
        "description": (
            "Append a note to notes.md. Use to record key findings, plans, file summaries, "
            "or any intermediate results you want to reference later."
        ),
        "input_schema": _schema(
            {"content": {"type": "string", "description": "Markdown content to append as a new timestamped note."}},
            ["content"],
        ),
        "strict": True,
    },
    {
        "name": "read_notes",
        "description": "Read the full contents of notes.md. Returns all previously saved notes.",
        "input_schema": _schema({}, []),
        "strict": True,
    },
]

# --- Token tracking & context compression ----------------------------------

TOKEN_COMPRESS_THRESHOLD = 20_000


def _serialize_messages(messages: list[dict]) -> str:
    """Flatten a messages list to plain text for summarization."""
    lines = []
    for msg in messages:
        role = msg["role"]
        content = msg["content"]
        if isinstance(content, str):
            lines.append(f"[{role}]: {content}")
        elif isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    btype = block.get("type")
                    if btype == "text":
                        lines.append(f"[{role}/text]: {block.get('text', '')}")
                    elif btype == "tool_use":
                        lines.append(f"[{role}/tool_use {block.get('name')}]: input={block.get('input')}")
                    elif btype == "tool_result":
                        snippet = str(block.get("content", ""))[:600]
                        lines.append(f"[{role}/tool_result]: {snippet}")
                else:
                    # SDK content block objects
                    btype = getattr(block, "type", None)
                    if btype == "text":
                        lines.append(f"[{role}/text]: {block.text}")
                    elif btype == "tool_use":
                        lines.append(f"[{role}/tool_use {block.name}]: input={block.input}")
                    elif btype == "thinking":
                        pass  # skip thinking blocks in summary
    return "\n".join(lines)


def _compress_history(messages: list[dict], client) -> list[dict]:
    """Replace older turns with a model-written summary to keep context lean.

    Keeps messages[0] (the original user task) and the last 4 messages (2 full
    turns) so tool_use/tool_result pairs remain intact.
    """
    # Need enough messages to be worth compressing.
    if len(messages) < 7:
        return messages

    keep_tail = 4
    to_summarize = messages[1:-keep_tail]
    tail = messages[-keep_tail:]

    history_text = _serialize_messages(to_summarize)
    prompt = (
        "The following is a partial history of an AI agent working on a task. "
        "Write a concise summary that preserves: all key findings, file contents encountered, "
        "decisions made, notes written, and any errors seen. Plain text, no headers.\n\n"
        + history_text
    )

    summary_resp = client.messages.create(
        model=MODEL,
        max_tokens=2000,
        messages=[{"role": "user", "content": prompt}],
    )
    summary_text = summary_resp.content[0].text

    summary_msg = {
        "role": "user",
        "content": f"[Summary of earlier work]\n{summary_text}",
    }
    print(
        f"  [compress] summarized {len(to_summarize)} messages into 1 summary block",
        file=sys.stderr,
    )
    return [messages[0], summary_msg] + tail


# --- Agent loop ------------------------------------------------------------

MODEL = "claude-opus-5-5"
MAX_ROUNDS = 30
SYSTEM = (
    "You are a small agent working in the user's current directory. Use the tools to inspect files "
    "and compute answers rather than guessing. When you have the answer, reply concisely. "
    "Use write_note to record important findings and intermediate results so you can reference them later."
)


def run_agent(question: str, client, max_rounds: int = MAX_ROUNDS, verbose: bool = False) -> str:
    messages: list[dict] = [{"role": "user", "content": question}]

    for round_num in range(max_rounds):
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

        # --- Token accounting ---
        usage = response.usage
        turn_in = getattr(usage, "input_tokens", 0)
        turn_out = getattr(usage, "output_tokens", 0)
        print(
            f"  [tokens] turn {round_num + 1}: in={turn_in:,}, out={turn_out:,}",
            file=sys.stderr,
        )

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
                print(f"  [tool] {block.name}({block.input}) -> {output[:200]!r}", file=sys.stderr)
            results.append({"type": "tool_result", "tool_use_id": block.id, "content": output, "is_error": is_error})
        messages.append({"role": "user", "content": results})

        # --- Compress context when input tokens exceed the threshold ---
        if turn_in > TOKEN_COMPRESS_THRESHOLD:
            messages = _compress_history(messages, client)

    return f"Stopped: reached {max_rounds} rounds without a final answer."


def main() -> None:
    import anthropic

    if len(sys.argv) < 2:
        sys.exit('usage: python agent.py "your question"')
    print(run_agent(" ".join(sys.argv[1:]), anthropic.Anthropic(), verbose=True))


if __name__ == "__main__":
    main()
