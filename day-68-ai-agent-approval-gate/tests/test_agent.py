import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1]))
import agent


@pytest.fixture
def db(tmp_path):
    connection = agent.connect(tmp_path / "test.db")
    yield connection
    connection.close()


def runs(db, name="load_prices"):
    return db.execute("SELECT runs FROM pipelines WHERE name = ?", (name,)).fetchone()[0]


def test_reading_needs_no_approval(db):
    assert agent.ask(db, "What is the status of load_prices?") == "load_prices: Failed"
    assert db.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == 0


def test_change_waits_for_a_human(db):
    assert agent.ask(db, "Fix load_prices").startswith("WAITING: request 1")
    assert runs(db) == 1


def test_approve_runs_exactly_once(db):
    agent.ask(db, "Fix load_prices")
    assert agent.approve(db, 1).startswith("DONE")
    assert "Nothing ran" in agent.approve(db, 1)
    assert runs(db) == 2


def test_rejected_request_can_never_run(db):
    agent.ask(db, "Fix load_prices")
    agent.reject(db, 1)
    assert "Nothing ran" in agent.approve(db, 1)
    assert runs(db) == 1


def test_already_fixed_pipeline_is_not_rerun(db):
    agent.ask(db, "Fix load_prices")
    agent.ask(db, "Fix load_prices")
    agent.approve(db, 1)
    assert agent.approve(db, 2).startswith("FAILED")
    assert runs(db) == 2


def test_unknown_request_id(db):
    assert "Nothing ran" in agent.approve(db, 99)


@pytest.mark.parametrize("tool, args", [
    ("delete_everything", {"pipeline": "load_prices"}),
    ("rerun_pipeline", {"pipeline": "made_up"}),
    ("rerun_pipeline", {"pipeline": "load_prices", "force": True}),
    ("rerun_pipeline", "load_prices"),
])
def test_bad_calls_go_back_to_the_model(db, tool, args):
    def model(messages):
        if messages[-1]["role"] == "tool":
            return {"answer": messages[-1]["content"]}
        return {"tool": tool, "args": args}
    assert agent.ask(db, "hi", model).startswith("ERROR")
    assert db.execute("SELECT COUNT(*) FROM approvals").fetchone()[0] == 0


def test_loop_always_stops(db):
    model = lambda messages: {"tool": "get_status", "args": {"pipeline": "load_prices"}}
    assert agent.ask(db, "hi", model).startswith("STOPPED")


def test_ollama_reply_goes_through_the_same_gate(db, monkeypatch):
    reply = {"message": {"content": "", "tool_calls": [
        {"function": {"name": "rerun_pipeline", "arguments": {"pipeline": "load_prices"}}}]}}
    monkeypatch.setattr(agent.urllib.request, "urlopen",
                        lambda *a, **k: io.BytesIO(json.dumps(reply).encode()))
    assert agent.ask(db, "Fix it", agent.ollama_model).startswith("WAITING")
    assert runs(db) == 1
