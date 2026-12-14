# miniagent

A minimal tool-using agent built straight on the `anthropic` Python SDK, with no frameworks and no Tool Runner. You can read the whole loop in `run_agent()` in `agent.py`.

## Tools

| Tool | What it does |
|---|---|
| `read_file(path)` | Returns a text file's contents |
| `list_dir(path)` | Lists a directory; subdirectories end with `/` |
| `run_python(code)` | Runs code in a fresh `python -c` subprocess in the current directory, with a 10 s timeout |

## Loop

1. It sends the message list and tools to `claude-opus-5-5`.
2. If the model asks for tools, it runs each one and appends all of the `tool_result` blocks in one user message, then calls the model again.
3. Otherwise it prints the answer. A refusal comes back as a message. It stops after 20 rounds.

## Run

```sh
uv sync
ant auth login        # or set ANTHROPIC_API_KEY
cd /some/throwaway/folder   # run_python executes code here
uv run --project /path/to/miniagent python /path/to/miniagent/agent.py "Which FX pair moved most in sample.csv"
```

> **Warning:** `run_python` runs whatever code the model writes, with your permissions. Only run the agent in a scratch folder.

## Test

```sh
uv run pytest
```

The tests use a fake client, so they make no API calls.
