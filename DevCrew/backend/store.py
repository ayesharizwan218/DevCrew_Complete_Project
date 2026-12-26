"""Projects live in Firestore if configured, otherwise in a local JSON file."""
import json, os, threading
from pathlib import Path
lock = threading.RLock()
_fs = None
if os.getenv("FIREBASE_CREDENTIALS"):
    import firebase_admin
    from firebase_admin import credentials, firestore
    firebase_admin.initialize_app(credentials.Certificate(os.environ["FIREBASE_CREDENTIALS"]))
    _fs = firestore.client().collection("projects")
FILE = Path(os.getenv("DATA_FILE", "data.json"))
name = "Firestore" if _fs else "Local JSON file"

def _read(): return json.loads(FILE.read_text("utf-8")) if FILE.exists() else {}
def all_():
    return [d.to_dict() for d in _fs.stream()] if _fs else list(_read().values())
def get(i):
    return _fs.document(i).get().to_dict() if _fs else _read().get(i)
def save(p):
    if _fs: return _fs.document(p["id"]).set(p)
    with lock:
        d = _read(); d[p["id"]] = p
        FILE.write_text(json.dumps(d, indent=1), "utf-8")
def delete(i):
    if _fs: return _fs.document(i).delete()
    with lock:
        d = _read(); d.pop(i, None)
        FILE.write_text(json.dumps(d), "utf-8")
