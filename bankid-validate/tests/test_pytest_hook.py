"""Tests for the Claude Code hook that runs pytest after file edits.

The test runner is always faked: the hook runs this suite, so calling it for real
from here would recurse.
"""

import importlib.util
import io
import json
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).resolve().parents[1]
REPO = PROJECT.parent
SCRIPT = PROJECT / ".claude" / "hooks" / "run_pytest.py"


@pytest.fixture
def hook():
    spec = importlib.util.spec_from_file_location("run_pytest", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FakeRunner:
    def __init__(self, returncode=0, stdout=""):
        self.result = subprocess.CompletedProcess([], returncode, stdout, "")
        self.calls = []

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        return self.result


def event(path, key="file_path", **extra):
    return io.StringIO(json.dumps({"tool_name": "Edit", "tool_input": {key: str(path)}, **extra}))


@pytest.mark.parametrize("name", ["src/bankid/iban.py", "tests/test_new.py", "README.md"])
def test_any_edit_inside_the_project_runs_pytest_there(hook, name):
    run = FakeRunner()
    assert hook.main(event(PROJECT / name), run) == 0
    (cmd, kwargs), = run.calls
    assert cmd[:2] == ["uv", "run"] and "pytest" in cmd
    assert Path(kwargs["cwd"]) == PROJECT


def test_relative_path_is_resolved_against_the_event_cwd(hook):
    run = FakeRunner()
    hook.main(event("src/bankid/iban.py", cwd=str(PROJECT)), run)
    assert len(run.calls) == 1


def test_notebook_edits_count(hook):
    run = FakeRunner()
    hook.main(event(PROJECT / "x.ipynb", key="notebook_path"), run)
    assert len(run.calls) == 1


@pytest.mark.parametrize("path", [
    REPO / "miniagent" / "agent.py",
    REPO / "bankid-validate-other" / "x.py",
    PROJECT / ".." / "README.md",
])
def test_edits_elsewhere_do_not_run_pytest(hook, path):
    run = FakeRunner()
    assert hook.main(event(path), run) == 0
    assert run.calls == []


def test_failure_is_sent_to_claude(hook, capsys):
    """Exit code 2 is what makes Claude Code show stderr to Claude."""
    assert hook.main(event(PROJECT / "a.py"), FakeRunner(1, "1 failed: test_x")) == 2
    assert "1 failed: test_x" in capsys.readouterr().err


def test_missing_uv_is_reported(hook, capsys):
    def run(cmd, **kwargs):
        raise FileNotFoundError("uv")

    assert hook.main(event(PROJECT / "a.py"), run) == 2
    assert "uv" in capsys.readouterr().err


def test_hung_tests_are_reported(hook, capsys):
    def run(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, kwargs["timeout"])

    assert hook.main(event(PROJECT / "a.py"), run) == 2
    assert "timed out" in capsys.readouterr().err


@pytest.mark.parametrize("root", [PROJECT, REPO], ids=["from-project", "from-repo-root"])
def test_hook_is_registered_for_sessions_started_in(root):
    settings = json.loads((root / ".claude" / "settings.json").read_text("utf-8"))
    (entry,) = settings["hooks"]["PostToolUse"]
    assert set(entry["matcher"].split("|")) == {"Edit", "Write", "NotebookEdit"}
    (handler,) = entry["hooks"]
    script = handler["command"].split('"')[1].replace("$CLAUDE_PROJECT_DIR", str(root))
    assert Path(script).resolve() == SCRIPT
