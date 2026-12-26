import uuid
from pathlib import Path
from typing import Any
from dotenv import load_dotenv
load_dotenv()
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from . import agents, auth, store, export, orchestrator as orch

app = FastAPI(title="Dev Crew")

class Project(BaseModel):
    title: str = Field(min_length=1, max_length=120, pattern=r"\S")
    description: str = Field(min_length=10, max_length=5000)
    type: str = Field(min_length=1)
    users: str = Field(min_length=1)
    features: str = Field(min_length=1)
    constraints: str = ""
    language: str = "English"

class Content(BaseModel):
    content: str = Field(min_length=1, max_length=100000)

def find(pid, uid, stage=None):
    p = store.get(pid, uid)
    if not p: raise HTTPException(404, "Project not found")
    if stage and stage not in orch.ORDER: raise HTTPException(404, "Unknown agent")
    return p

@app.get("/api/status")
def status():
    return {"ai": agents.configured(), "database": store.name}

@app.get("/api/auth/config")
def auth_config():
    config = auth.web_config()
    client_configured = config is not None
    admin_configured = store.firebase_app is not None
    return {
        "configured": client_configured and admin_configured,
        "clientConfigured": client_configured,
        "adminConfigured": admin_configured,
        "config": config,
    }

@app.get("/api/projects")
def projects(user: dict[str, Any] = Depends(auth.require_user)):
    return store.all_(user["uid"])

@app.post("/api/projects", status_code=201)
def create(body: Project, user: dict[str, Any] = Depends(auth.require_user)):
    p = {**body.model_dump(), "id": uuid.uuid4().hex, "created": orch.now(), "history": [],
         "owner_uid": user["uid"], "outputs": {s: orch.blank() for s in orch.ORDER}}
    orch.log(p, "Project submitted to Main Orchestrator"); store.save(p)
    return p

@app.get("/api/projects/{pid}")
def one(pid: str, user: dict[str, Any] = Depends(auth.require_user)):
    return find(pid, user["uid"])

@app.put("/api/projects/{pid}")
def update(pid: str, body: Project, user: dict[str, Any] = Depends(auth.require_user)):
    p = find(pid, user["uid"]); p.update(body.model_dump())
    for o in p["outputs"].values():
        if o["content"]: o["status"] = "outdated"
    orch.log(p, "Project details edited"); store.save(p)
    return p

@app.delete("/api/projects/{pid}")
def remove(pid: str, user: dict[str, Any] = Depends(auth.require_user)):
    find(pid, user["uid"]); store.delete(pid, user["uid"]); return {"deleted": pid}

@app.post("/api/projects/{pid}/agents/{stage}/generate")
def generate(pid: str, stage: str, user: dict[str, Any] = Depends(auth.require_user)):
    p = find(pid, user["uid"], stage)
    if not agents.configured(): raise HTTPException(503, "AI is not configured. Set LLM_API_KEY and LLM_MODEL in .env (see README).")
    try: orch.generate(p, stage)
    except PermissionError as e: raise HTTPException(409, str(e))
    except RuntimeError as e: raise HTTPException(502, str(e))
    return p

@app.put("/api/projects/{pid}/agents/{stage}")
def edit(pid: str, stage: str, body: Content, user: dict[str, Any] = Depends(auth.require_user)):
    p = find(pid, user["uid"], stage)
    orch.set_content(p, stage, body.content); orch.log(p, f"{stage} edited"); store.save(p)
    return p

@app.post("/api/projects/{pid}/agents/{stage}/approve")
def approve(pid: str, stage: str, user: dict[str, Any] = Depends(auth.require_user)):
    p = find(pid, user["uid"], stage); o = p["outputs"][stage]
    if o["status"] != "draft": raise HTTPException(409, "Only a current draft can be approved.")
    o["status"] = "approved"; orch.log(p, f"{stage} approved"); store.save(p)
    return p

def attachment(data, name):
    return Response(data, media_type="application/octet-stream", headers={"Content-Disposition": f'attachment; filename="{name}"'})

@app.get("/api/projects/{pid}/export/{fmt}")
def export_doc(pid: str, fmt: str, stage: str = "", user: dict[str, Any] = Depends(auth.require_user)):
    p = find(pid, user["uid"], stage or None)
    if fmt not in ("pdf", "docx"): raise HTTPException(404, "Use pdf or docx")
    parts = [f"# {p['title']}: {agents.AGENTS[s][0]}\nStatus: {p['outputs'][s]['status']}\n\n{p['outputs'][s]['content']}"
             for s in ([stage] if stage else orch.ORDER) if p["outputs"][s]["content"]]
    if not parts: raise HTTPException(404, "Nothing to export yet. Generate an output first.")
    make = export.to_pdf if fmt == "pdf" else export.to_docx
    return attachment(make("\n\n".join(parts)), f"devcrew-{stage or 'all'}.{fmt}")

@app.get("/api/projects/{pid}/code.zip")
def code_files(pid: str, user: dict[str, Any] = Depends(auth.require_user)):
    data = export.code_zip(find(pid, user["uid"])["outputs"]["development"]["content"])
    if not data: raise HTTPException(404, "No code blocks in the development output yet.")
    return attachment(data, "devcrew-code.zip")

app.mount("/", StaticFiles(directory=Path(__file__).parent.parent / "frontend", html=True))
