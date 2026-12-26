import io, zipfile
import os, tempfile
os.environ["DATA_FILE"] = os.path.join(tempfile.mkdtemp(), "t.json")
from fastapi.testclient import TestClient
from backend.main import app
from backend import agents
c = TestClient(app)
P = dict(title="Library", description="A library management app", type="Web", users="Students", features="Search")

def test_pages_and_validation():
    assert c.get("/index.html").status_code == 200
    assert c.post("/api/projects", json={}).status_code == 422

def test_approval_gates(monkeypatch):
    monkeypatch.setattr(agents, "configured", lambda: True)
    monkeypatch.setattr(agents, "call_llm", lambda s, p: "test draft")
    u = f"/api/projects/{c.post('/api/projects', json=P).json()['id']}"
    assert c.post(u + "/agents/architecture/generate").status_code == 409
    assert c.post(u + "/agents/requirements/generate").status_code == 200
    assert c.post(u + "/agents/requirements/approve").status_code == 200
    assert c.post(u + "/agents/architecture/generate").status_code == 200
    r = c.put(u + "/agents/requirements", json={"content": "changed"}).json()
    assert r["outputs"]["architecture"]["status"] == "outdated"
    assert c.delete(u).status_code == 200

def test_exports():
    u = f"/api/projects/{c.post('/api/projects', json=P).json()['id']}"
    assert c.get(u + "/export/pdf").status_code == 404
    md = "# Title\n\n- item\n\nاردو متن\n\n| ID | Status |\n|---|---|\n| T1 | Pending |\n\n```python path=app/main.py\nprint(1)\n```\n\n```js path=../bad.js\nx\n```\n"
    c.put(u + "/agents/development", json={"content": md})
    assert c.get(u + "/export/pdf").content.startswith(b"%PDF")
    assert c.get(u + "/export/docx?stage=development").content.startswith(b"PK")
    names = zipfile.ZipFile(io.BytesIO(c.get(u + "/code.zip").content)).namelist()
    assert names == ["app/main.py", "snippet_2.js"]
