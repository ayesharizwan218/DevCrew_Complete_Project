"""Main Orchestrator: order, approval gates, context passing and history."""
import json
from datetime import datetime, timezone
from . import agents, store

ORDER = list(agents.AGENTS)
INPUTS = ("title", "description", "type", "users", "features", "constraints", "language")
now = lambda: datetime.now(timezone.utc).isoformat(timespec="seconds")

def log(p, text): p["history"].append({"at": now(), "text": text})

def blank(): return {"status": "pending", "content": "", "error": "", "versions": []}

def reset_after(p, stage):
    for s in ORDER[ORDER.index(stage) + 1:]:
        o = p["outputs"][s]
        if o["content"]: o["status"] = "outdated"

def set_content(p, stage, text):
    o = p["outputs"][stage]
    o.update(status="draft", content=text, error="")
    o["versions"].append({"at": now(), "content": text})
    reset_after(p, stage)

def generate(p, stage):
    before = ORDER[:ORDER.index(stage)]
    missing = [s for s in before if p["outputs"][s]["status"] != "approved"]
    if missing: raise PermissionError(f"Approve the {missing[0]} output first.")
    context = {"project": {k: p[k] for k in INPUTS}, "approved": {s: p["outputs"][s]["content"] for s in before}}
    name, task = agents.AGENTS[stage]
    p["outputs"][stage].update(status="running", error=""); log(p, f"{name} started"); store.save(p)
    try:
        text = agents.call_llm(f"You are the {name} of Dev Crew. {task} Reply in Markdown in the project's input language.", json.dumps(context))
    except Exception as e:
        p["outputs"][stage].update(status="failed", error=str(e)[:300]); log(p, f"{name} failed"); store.save(p)
        raise RuntimeError("Agent call failed: " + str(e)[:200])
    set_content(p, stage, text); log(p, f"{name} produced a draft"); store.save(p)
