# Day 68 · AI · Agent that asks before it acts

A small AI agent for data pipelines. It can **look** on its own. It must **ask you** before it changes anything.

```mermaid
flowchart TD
    Q[You ask] --> M[Model picks a tool]
    M --> C{Valid call?}
    C -- No --> M
    C -- Yes --> R{Does it change<br/>something?}
    R -- No: read --> T[Run it now]
    T --> M
    R -- Yes: rerun --> S[(Save as PENDING<br/>and stop)]
    S --> H{You decide}
    H -- approve --> X[Run the saved call once]
    H -- reject --> N[Nothing runs]
    M -- finished --> A[Answer]
```

## Run it
No key or download needed. The default "model" is a few simple rules, and the pipelines are fake rows in SQLite.
```bash
cd day-68-ai-agent-approval-gate
pip install -r requirements.txt
python agent.py ask "Fix load_prices"   # WAITING: request 1 ...
python agent.py list
python agent.py approve 1               # DONE
python agent.py approve 1               # not pending, nothing ran
python -m pytest -q
```
Start over: delete `agent.db`.

## Use a real local model (optional)
```bash
ollama pull llama3.2
python agent.py ask "Check load_prices and fix it" --ollama
```
The tests use a fake Ollama reply. A real model may pick different steps, but every rerun still has to pass the gate.

## The key piece
```sql
UPDATE approvals SET status = 'APPROVED'
WHERE id = 1 AND status = 'PENDING'
```
- 1 row changed: you are first, so the tool runs.
- 0 rows changed: already decided, so nothing runs.

## Good to know
- The gate is in the code, not the prompt. The model can't talk its way past it.
- Approve runs the saved tool and inputs. The model is not asked again.
- If the pipeline was fixed while you waited, the rerun is refused.
- There is no login here. A real app must also check **who** is approving.

## Try this
Make old requests expire. In `decide`, add this to the `WHERE`:
```sql
AND created_at > datetime('now', '-30 minutes')
```
Then write a test that sets `created_at` to an hour ago and checks that nothing ran.
