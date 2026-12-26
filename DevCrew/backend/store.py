"""Projects live in Firestore if configured, otherwise in a local JSON file."""
import json, os, threading
from pathlib import Path
lock = threading.RLock()
_fs = None
firebase_app = None
service_account_json = os.getenv("FIREBASE_CREDENTIALS_JSON")
credentials_path = os.getenv("FIREBASE_CREDENTIALS")
if service_account_json or credentials_path:
    import firebase_admin
    from firebase_admin import credentials, firestore
    credential = (credentials.Certificate(json.loads(service_account_json))
                  if service_account_json else credentials.Certificate(credentials_path))
    firebase_app = firebase_admin.initialize_app(credential)
    _fs = firestore.client(app=firebase_app).collection("projects")
FILE = Path(os.getenv("DATA_FILE", "data.json"))
name = "Firestore" if _fs else "Local JSON file"

def _read(): return json.loads(FILE.read_text("utf-8")) if FILE.exists() else {}
def all_(owner_uid):
    if _fs:
        return [d.to_dict() for d in _fs.where("owner_uid", "==", owner_uid).stream()]
    return [p for p in _read().values() if p.get("owner_uid") == owner_uid]
def get(i, owner_uid):
    p = _fs.document(i).get().to_dict() if _fs else _read().get(i)
    return p if p and p.get("owner_uid") == owner_uid else None
def save(p):
    if _fs: return _fs.document(p["id"]).set(p)
    with lock:
        d = _read(); d[p["id"]] = p
        FILE.write_text(json.dumps(d, indent=1), "utf-8")
def delete(i, owner_uid):
    if _fs:
        ref = _fs.document(i)
        p = ref.get().to_dict()
        if p and p.get("owner_uid") == owner_uid: return ref.delete()
        return None
    with lock:
        d = _read()
        if d.get(i, {}).get("owner_uid") == owner_uid: d.pop(i)
        FILE.write_text(json.dumps(d), "utf-8")
