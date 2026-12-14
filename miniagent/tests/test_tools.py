import sys

import agent


def test_read_file_returns_content(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "a.txt").write_text("hello\nworld", encoding="utf-8")
    assert agent.read_file("a.txt") == "hello\nworld"


def test_read_file_missing_returns_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert agent.read_file("nope.txt").startswith("Error:")


def test_list_dir_lists_files_and_dirs(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "b.txt").write_text("x")
    (tmp_path / "a.csv").write_text("x")
    (tmp_path / "sub").mkdir()
    assert agent.list_dir(".") == "a.csv\nb.txt\nsub/"


def test_list_dir_missing_returns_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert agent.list_dir("missing").startswith("Error:")


def test_run_python_captures_stdout(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = agent.run_python("print(6 * 7)")
    assert "42" in out
    assert "exit code: 0" in out


def test_run_python_captures_stderr_and_exit_code(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = agent.run_python("raise ValueError('boom')")
    assert "ValueError: boom" in out
    assert "exit code: 1" in out


def test_run_python_times_out(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    out = agent.run_python("while True: pass", timeout=1)
    assert out.startswith("Error: timed out after 1s")


def test_run_python_runs_in_cwd(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    agent.run_python("open('made.txt', 'w').write('hi')")
    assert (tmp_path / "made.txt").read_text() == "hi"


def test_execute_tool_dispatches(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "f.txt").write_text("data")
    assert agent.execute_tool("read_file", {"path": "f.txt"}) == ("data", False)


def test_execute_tool_unknown_is_error():
    text, is_error = agent.execute_tool("rm_rf", {})
    assert is_error
    assert "unknown tool" in text.lower()


def test_execute_tool_error_string_flags_is_error(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    text, is_error = agent.execute_tool("read_file", {"path": "missing"})
    assert is_error
