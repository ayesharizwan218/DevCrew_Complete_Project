import io, zipfile
import os, tempfile
os.environ["DATA_FILE"] = os.path.join(tempfile.mkdtemp(), "t.json")
from fastapi.testclient import TestClient
from backend.main import app
from backend import agents, auth, store
from backend.auth import require_user
c = TestClient(app)
P = dict(title="Library", description="A library management app", type="Web", users="Students", features="Search")

def as_user(uid):
    app.dependency_overrides[require_user] = lambda: {"uid": uid, "email": f"{uid}@example.com"}

as_user("test-user")

def test_pages_and_validation():
    assert c.get("/index.html").status_code == 200
    assert c.get("/js/firebase-auth.js").status_code == 200
    assert c.post("/api/projects", json={}).status_code == 422

def test_authentication_and_project_ownership(monkeypatch):
    app.dependency_overrides.pop(require_user)
    assert c.get("/api/projects").status_code == 401

    monkeypatch.setattr(
        auth.firebase_auth,
        "verify_id_token",
        lambda token, app, check_revoked: {"uid": "owner", "email": "owner@example.com"},
    )
    headers = {"Authorization": "Bearer valid-test-token"}
    assert c.get("/api/projects", headers=headers).status_code == 503
    monkeypatch.setattr(store, "firebase_app", object())
    project = c.post("/api/projects", json=P, headers=headers).json()
    assert project["owner_uid"] == "owner"
    assert c.get("/api/projects", headers=headers).json()[0]["id"] == project["id"]
    assert c.get("/api/projects").status_code == 401

    monkeypatch.setattr(
        auth.firebase_auth,
        "verify_id_token",
        lambda token, app, check_revoked: {"uid": "another-user"},
    )
    other_headers = {"Authorization": "Bearer another-valid-test-token"}
    assert c.get("/api/projects", headers=other_headers).json() == []
    assert c.get(f"/api/projects/{project['id']}", headers=other_headers).status_code == 404
    as_user("test-user")

def test_auth_config_reports_missing_settings(monkeypatch):
    for key in ("FIREBASE_WEB_API_KEY", "FIREBASE_AUTH_DOMAIN", "FIREBASE_PROJECT_ID", "FIREBASE_APP_ID"):
        monkeypatch.delenv(key, raising=False)
    result = c.get("/api/auth/config")
    assert result.status_code == 200
    assert result.json() == {
        "configured": False,
        "clientConfigured": False,
        "adminConfigured": False,
        "config": None,
    }

def test_auth_config_exposes_only_public_web_settings(monkeypatch):
    monkeypatch.setenv("FIREBASE_WEB_API_KEY", "public-key")
    monkeypatch.setenv("FIREBASE_AUTH_DOMAIN", "example.firebaseapp.com")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "example")
    monkeypatch.setenv("FIREBASE_APP_ID", "app-id")
    monkeypatch.setattr(store, "firebase_app", object())
    assert c.get("/api/auth/config").json() == {
        "configured": True,
        "clientConfigured": True,
        "adminConfigured": True,
        "config": {
            "apiKey": "public-key",
            "authDomain": "example.firebaseapp.com",
            "projectId": "example",
            "appId": "app-id",
        },
    }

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
