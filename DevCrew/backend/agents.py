"""The four specialist agents and the single shared LLM connection."""
import json, os, urllib.request

AGENTS = {
 "requirements": ("Requirements & Planning Agent", "Write an SRS-style document: Project Overview, Problem Description, Scope, Functional Requirements (FR-01...), Non-Functional Requirements (NFR-01...), Target Users, Constraints, Assumptions."),
 "architecture": ("Design / Architect Agent", "Give: Architecture Overview, Proposed Architecture, Modules, Database Design and Entities, Data Flow, UML guidance. Include Mermaid blocks fenced with ```mermaid for architecture, use case (as a flowchart), class diagram and ERD."),
 "development": ("Development Agent", "Give DRAFT starter code and guidance: Technology Stack, Folder and File Structure, Starter Code with one fenced block per file, each opening line written as ```language path=folder/file.ext, Implementation Steps, Dependencies, Setup and Execution. Never call it production-ready."),
 "qa": ("Quality Assurance & Delivery Agent", "Give: Testing Overview, functional test case table (ID, priority, steps, expected, actual, status=Pending), non-functional scenarios, Identified Issues, Quality Checklist, Delivery Recommendations. Nothing has been executed; never claim otherwise."),
}

def configured():
    return bool(os.getenv("N8N_WEBHOOK_URL") or os.getenv("LLM_API_KEY"))

def _post(url, body, headers):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.load(r)

def call_llm(system, prompt):
    hook = os.getenv("N8N_WEBHOOK_URL")
    if hook:
        secret = os.getenv("N8N_SECRET", "")
        return _post(hook, {"system": system, "prompt": prompt}, {"X-DevCrew-Secret": secret})["content"]
    base = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1").rstrip("/")
    data = _post(base + "/chat/completions", {"model": os.environ["LLM_MODEL"], "messages": [
        {"role": "system", "content": system}, {"role": "user", "content": prompt}]},
        {"Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    return data["choices"][0]["message"]["content"]
