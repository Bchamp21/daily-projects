"""A small AI agent that can look freely, but must ask before it changes anything."""
import argparse
import json
import os
import sqlite3
import urllib.request
from pathlib import Path

DB = Path(__file__).parent / "agent.db"
MAX_STEPS = 4


def connect(path=DB):
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS pipelines (name TEXT PRIMARY KEY, status TEXT, runs INTEGER);
        CREATE TABLE IF NOT EXISTS approvals (
            id INTEGER PRIMARY KEY, tool TEXT, args TEXT, status TEXT DEFAULT 'PENDING',
            result TEXT, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
        INSERT OR IGNORE INTO pipelines VALUES ('load_prices', 'Failed', 1), ('load_news', 'Succeeded', 1);
    """)
    db.commit()
    return db


# ---------- Tools: plain functions the model can ask for ----------
def get_status(db, pipeline):
    return db.execute("SELECT status FROM pipelines WHERE name = ?", (pipeline,)).fetchone()[0]


def rerun_pipeline(db, pipeline):
    # Check again at run time: someone may have fixed it while we waited for approval.
    done = db.execute(
        "UPDATE pipelines SET status = 'Succeeded', runs = runs + 1 WHERE name = ? AND status = 'Failed'",
        (pipeline,))
    if done.rowcount == 0:
        raise ValueError(f"{pipeline} is not Failed any more, so nothing was rerun")
    return f"{pipeline} was rerun"


TOOLS = {
    "get_status": {"run": get_status, "needs_approval": False, "about": "Read a pipeline's status"},
    "rerun_pipeline": {"run": rerun_pipeline, "needs_approval": True, "about": "Rerun a failed pipeline"},
}


def check_call(db, tool, args):
    """Return an error message, or None if the call is safe to use."""
    if tool not in TOOLS:
        return f"unknown tool: {tool}"
    if not isinstance(args, dict) or set(args) != {"pipeline"}:
        return "args must be exactly: pipeline"
    if not db.execute("SELECT 1 FROM pipelines WHERE name = ?", (str(args["pipeline"]),)).fetchone():
        return f"unknown pipeline: {args['pipeline']}"
    return None


# ---------- Models: take the messages, return a tool call or an answer ----------
def offline_model(messages):
    """Simple rules that stand in for an LLM, so the demo needs no key or download."""
    question = messages[0]["content"].lower()
    pipeline = "load_news" if "news" in question else "load_prices"
    last = messages[-1]
    if last["role"] == "user":
        return {"tool": "get_status", "args": {"pipeline": pipeline}}
    if last["content"] == "Failed" and any(w in question for w in ("fix", "rerun", "restart")):
        return {"tool": "rerun_pipeline", "args": {"pipeline": pipeline}}
    return {"answer": f"{pipeline}: {last['content']}"}


def ollama_model(messages):
    """Ask a local Ollama model. It must be a model that supports tools."""
    tools = [{"type": "function", "function": {
        "name": name, "description": tool["about"],
        "parameters": {"type": "object", "required": ["pipeline"],
                       "properties": {"pipeline": {"type": "string", "enum": ["load_prices", "load_news"]}}},
    }} for name, tool in TOOLS.items()]
    body = {"model": os.getenv("OLLAMA_MODEL", "llama3.2"), "messages": messages, "tools": tools, "stream": False}
    url = os.getenv("OLLAMA_URL", "http://localhost:11434") + "/api/chat"
    request = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=120) as response:
        message = json.load(response)["message"]
    if message.get("tool_calls"):
        call = message["tool_calls"][0]["function"]  # one step at a time
        return {"tool": call["name"], "args": call["arguments"]}
    return {"answer": message["content"]}


# ---------- The agent loop ----------
def ask(db, question, model=offline_model):
    messages = [{"role": "user", "content": question}]
    for _ in range(MAX_STEPS):
        step = model(messages)
        if "answer" in step:
            return step["answer"]
        tool, args = step["tool"], step["args"]
        error = check_call(db, tool, args)
        if error:
            result = f"ERROR: {error}"
        elif TOOLS[tool]["needs_approval"]:
            # STOP here. Save the request; do not run it.
            row = db.execute("INSERT INTO approvals (tool, args) VALUES (?, ?)", (tool, json.dumps(args)))
            db.commit()
            return f"WAITING: request {row.lastrowid} wants {tool} {json.dumps(args)}"
        else:
            result = TOOLS[tool]["run"](db, **args)
        messages.append({"role": "assistant", "content": "",
                         "tool_calls": [{"function": {"name": tool, "arguments": args}}]})
        messages.append({"role": "tool", "tool_name": tool, "content": result})
    return "STOPPED: too many steps"


# ---------- The human's side ----------
def decide(db, request_id, new_status):
    """Move PENDING -> APPROVED or REJECTED. Only the first decision wins."""
    changed = db.execute(
        "UPDATE approvals SET status = ? WHERE id = ? AND status = 'PENDING'", (new_status, request_id))
    db.commit()
    return changed.rowcount == 1


def approve(db, request_id):
    if not decide(db, request_id, "APPROVED"):
        return f"Request {request_id} is not pending. Nothing ran."
    # Run the SAVED call. The model is not asked again, so it can't change its mind.
    tool, args = db.execute("SELECT tool, args FROM approvals WHERE id = ?", (request_id,)).fetchone()
    try:
        status, result = "DONE", TOOLS[tool]["run"](db, **json.loads(args))
    except ValueError as error:
        status, result = "FAILED", str(error)
    db.execute("UPDATE approvals SET status = ?, result = ? WHERE id = ?", (status, result, request_id))
    db.commit()
    return f"{status}: {result}"


def reject(db, request_id):
    if decide(db, request_id, "REJECTED"):
        return f"Request {request_id} rejected. Nothing ran."
    return f"Request {request_id} is not pending."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    ask_command = commands.add_parser("ask")
    ask_command.add_argument("question")
    ask_command.add_argument("--ollama", action="store_true", help="use a local Ollama model")
    commands.add_parser("list")
    for name in ("approve", "reject"):
        commands.add_parser(name).add_argument("id", type=int)
    options = parser.parse_args()

    db = connect()
    if options.command == "ask":
        print(ask(db, options.question, ollama_model if options.ollama else offline_model))
    elif options.command == "list":
        for row in db.execute("SELECT id, status, tool, args, result FROM approvals ORDER BY id"):
            print(*row, sep=" | ")
    else:
        print({"approve": approve, "reject": reject}[options.command](db, options.id))


if __name__ == "__main__":
    main()
