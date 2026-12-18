"""Tests for miniagent extensions: notes tools, token display, and context compression."""

from __future__ import annotations

import types

import pytest


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_text_block(text: str):
    b = types.SimpleNamespace()
    b.type = "text"
    b.text = text
    return b


def _make_tool_use_block(name: str, input_: dict, id_: str = "tu_1"):
    b = types.SimpleNamespace()
    b.type = "tool_use"
    b.name = name
    b.input = input_
    b.id = id_
    return b


# ---------------------------------------------------------------------------
# write_note / read_notes
# ---------------------------------------------------------------------------

def test_write_and_read_notes(tmp_path, monkeypatch):
    import agent as agent_mod
    monkeypatch.setattr(agent_mod, "NOTES_FILE", str(tmp_path / "notes.md"))

    result = agent_mod.write_note("first finding")
    assert result.startswith("Note saved")

    notes = agent_mod.read_notes()
    assert "first finding" in notes

    agent_mod.write_note("second finding")
    notes = agent_mod.read_notes()
    assert "second finding" in notes
    assert notes.count("##") == 2


def test_read_notes_missing_file(tmp_path, monkeypatch):
    import agent as agent_mod
    monkeypatch.setattr(agent_mod, "NOTES_FILE", str(tmp_path / "nonexistent.md"))
    assert agent_mod.read_notes() == "(no notes yet)"


def test_execute_tool_write_note(tmp_path, monkeypatch):
    import agent as agent_mod
    monkeypatch.setattr(agent_mod, "NOTES_FILE", str(tmp_path / "notes.md"))
    result, is_error = agent_mod.execute_tool("write_note", {"content": "hello"})
    assert not is_error
    assert "saved" in result.lower()


def test_execute_tool_read_notes_no_args(tmp_path, monkeypatch):
    import agent as agent_mod
    monkeypatch.setattr(agent_mod, "NOTES_FILE", str(tmp_path / "notes.md"))
    result, is_error = agent_mod.execute_tool("read_notes", {})
    assert not is_error
    assert result == "(no notes yet)"


# ---------------------------------------------------------------------------
# _serialize_messages
# ---------------------------------------------------------------------------

def test_serialize_plain_string_message():
    from agent import _serialize_messages
    msgs = [{"role": "user", "content": "hello world"}]
    out = _serialize_messages(msgs)
    assert "[user]: hello world" in out


def test_serialize_sdk_text_block():
    from agent import _serialize_messages
    block = _make_text_block("assistant reply")
    msgs = [{"role": "assistant", "content": [block]}]
    out = _serialize_messages(msgs)
    assert "assistant reply" in out


def test_serialize_sdk_tool_use_block():
    from agent import _serialize_messages
    block = _make_tool_use_block("read_file", {"path": "foo.py"})
    msgs = [{"role": "assistant", "content": [block]}]
    out = _serialize_messages(msgs)
    assert "read_file" in out
    assert "foo.py" in out


def test_serialize_dict_tool_result():
    from agent import _serialize_messages
    msgs = [{"role": "user", "content": [{"type": "tool_result", "tool_use_id": "x", "content": "file contents here"}]}]
    out = _serialize_messages(msgs)
    assert "file contents here" in out


# ---------------------------------------------------------------------------
# _compress_history
# ---------------------------------------------------------------------------

class _MockSummaryClient:
    """Fake Anthropic client whose messages.create returns a canned summary."""

    def __init__(self, summary: str = "SUMMARY"):
        self.called = False
        self._summary = summary

        def _create(**kwargs):
            self.called = True
            resp = types.SimpleNamespace()
            resp.content = [_make_text_block(self._summary)]
            return resp

        self.messages = types.SimpleNamespace(create=_create)


def _build_messages(n_turns: int) -> list[dict]:
    """Return a realistic messages list with n_turns full tool-use rounds."""
    msgs: list[dict] = [{"role": "user", "content": "do the task"}]
    for i in range(n_turns):
        tool_block = _make_tool_use_block("read_file", {"path": f"file{i}.py"}, id_=f"tu_{i}")
        msgs.append({"role": "assistant", "content": [tool_block]})
        msgs.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": f"tu_{i}", "content": f"contents of file{i}"}]})
    return msgs


def test_compress_calls_summary_model():
    from agent import _compress_history
    client = _MockSummaryClient("the agent read three files")
    msgs = _build_messages(5)  # 11 messages total
    _compress_history(msgs, client)
    assert client.called


def test_compress_preserves_original_question():
    from agent import _compress_history
    client = _MockSummaryClient()
    msgs = _build_messages(5)
    compressed = _compress_history(msgs, client)
    assert compressed[0] == msgs[0]


def test_compress_summary_in_second_message():
    from agent import _compress_history
    client = _MockSummaryClient("MY SUMMARY TEXT")
    msgs = _build_messages(5)
    compressed = _compress_history(msgs, client)
    assert "MY SUMMARY TEXT" in compressed[1]["content"]


def test_compress_keeps_tail_intact():
    from agent import _compress_history
    client = _MockSummaryClient()
    msgs = _build_messages(5)
    compressed = _compress_history(msgs, client)
    assert compressed[-4:] == msgs[-4:]


def test_compress_total_length_reduced():
    from agent import _compress_history
    client = _MockSummaryClient()
    msgs = _build_messages(6)  # 13 messages
    compressed = _compress_history(msgs, client)
    assert len(compressed) < len(msgs)


def test_compress_skips_short_history():
    from agent import _compress_history
    client = _MockSummaryClient()
    msgs = _build_messages(2)  # 5 messages — below threshold
    compressed = _compress_history(msgs, client)
    assert not client.called
    assert compressed == msgs


# ---------------------------------------------------------------------------
# TOOLS schema sanity
# ---------------------------------------------------------------------------

def test_all_tools_have_required_keys():
    from agent import TOOLS
    for tool in TOOLS:
        assert "name" in tool
        assert "description" in tool
        assert "input_schema" in tool


def test_read_notes_schema_no_required_params():
    from agent import TOOLS
    rn = next(t for t in TOOLS if t["name"] == "read_notes")
    assert rn["input_schema"]["required"] == []


def test_write_note_schema_requires_content():
    from agent import TOOLS
    wn = next(t for t in TOOLS if t["name"] == "write_note")
    assert "content" in wn["input_schema"]["required"]
