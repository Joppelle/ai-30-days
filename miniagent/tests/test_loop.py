import copy
from types import SimpleNamespace

import agent


def text(t):
    return SimpleNamespace(type="text", text=t)


def tool_use(id_, name, input_):
    return SimpleNamespace(type="tool_use", id=id_, name=name, input=input_)


def resp(stop_reason, *blocks):
    usage = SimpleNamespace(input_tokens=100, output_tokens=50)
    return SimpleNamespace(stop_reason=stop_reason, content=list(blocks), usage=usage)


class FakeClient:
    """Mimics client.beta.messages.create, returning scripted responses."""

    def __init__(self, responses):
        self._responses = iter(responses)
        self.calls = []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(copy.deepcopy(kwargs))
        return next(self._responses)


def test_end_turn_returns_text_after_one_call():
    client = FakeClient([resp("end_turn", text("Hi there"))])
    assert agent.run_agent("hello", client) == "Hi there"
    assert len(client.calls) == 1
    assert client.calls[0]["messages"] == [{"role": "user", "content": "hello"}]
    assert client.calls[0]["model"] == "claude-opus-5-5"
    assert {t["name"] for t in client.calls[0]["tools"]} == {"read_file", "list_dir", "run_python", "write_note", "read_notes"}


def test_tool_use_runs_tool_and_sends_result(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "f.txt").write_text("secret")
    client = FakeClient([
        resp("tool_use", text("Reading"), tool_use("t1", "read_file", {"path": "f.txt"})),
        resp("end_turn", text("It says secret")),
    ])
    assert agent.run_agent("what's in f.txt?", client) == "It says secret"
    assert len(client.calls) == 2
    msgs = client.calls[1]["messages"]
    assert msgs[1]["role"] == "assistant"
    assert msgs[2] == {
        "role": "user",
        "content": [{"type": "tool_result", "tool_use_id": "t1", "content": "secret", "is_error": False}],
    }


def test_parallel_tool_uses_return_in_single_user_message(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "f.txt").write_text("x")
    client = FakeClient([
        resp("tool_use",
             tool_use("a", "list_dir", {"path": "."}),
             tool_use("b", "read_file", {"path": "missing"})),
        resp("end_turn", text("done")),
    ])
    agent.run_agent("go", client)
    results = client.calls[1]["messages"][2]["content"]
    assert [r["tool_use_id"] for r in results] == ["a", "b"]
    assert results[0]["is_error"] is False
    assert results[1]["is_error"] is True


def test_stops_after_20_rounds(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    forever = [resp("tool_use", tool_use(f"t{i}", "list_dir", {"path": "."})) for i in range(100)]
    client = FakeClient(forever)
    out = agent.run_agent("loop", client)
    assert len(client.calls) == agent.MAX_ROUNDS
    assert f"{agent.MAX_ROUNDS} rounds" in out


def test_refusal_returns_message_without_running_tools(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    client = FakeClient([resp("refusal")])
    out = agent.run_agent("bad", client)
    assert "declined" in out.lower()
    assert len(client.calls) == 1
