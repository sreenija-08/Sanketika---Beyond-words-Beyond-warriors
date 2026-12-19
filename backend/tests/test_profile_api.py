"""Profile page API: own data only, validation, persistence, protected fields, picture upload, password change."""
import base64
import io
import time

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app

client = TestClient(app)
PW = "ProfilePass#2026"


def _user(tag: str, name: str = None):
    email = f"profile_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    name = name or f"Profile {tag.title()}"
    assert client.post("/api/auth/register", json={"name": name, "email": email, "password": PW, "password_confirmation": PW}).status_code == 201
    return email, _login(email)


def _login(email, pw=PW):
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def _png(w=600, h=400, color=(120, 40, 200)):
    buf = io.BytesIO()
    Image.new("RGB", (w, h), color).save(buf, "PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def test_profile_requires_login():
    for method, path in (("GET", "/api/v1/profile"), ("PATCH", "/api/v1/profile"), ("GET", "/api/v1/profile/avatar"),
                         ("PUT", "/api/v1/profile/avatar"), ("DELETE", "/api/v1/profile/avatar")):
        assert client.request(method, path, json={}).status_code in (401, 403), path


def test_new_account_shows_its_own_details_and_placeholders():
    email, h = _user("fresh", "Asha Devi Reddy")
    p = client.get("/api/v1/profile", headers=h).json()
    assert p["name"] == "Asha Devi Reddy" and p["email"] == email
    assert p["phone"] is None and p["preferred_language"] is None and p["has_avatar"] is False
    assert p["account_status"] == "Active" and p["email_verified"] is False and p["created_at"]
    assert "password_hash" not in p and "token_version" not in p
    me = client.get("/api/auth/me", headers=h).json()
    assert me["id"] == p["id"] and me["preferred_language"] is None


def test_update_persists_and_only_changes_sent_fields():
    email, h = _user("edit")
    r = client.patch("/api/v1/profile", json={"name": "  Ravi   Kumar  ", "phone": "+91 98765-43210", "preferred_language": "te"}, headers=h)
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["name"] == "Ravi Kumar" and p["phone"] == "+919876543210" and p["preferred_language"] == "te"
    assert p["preferred_language_name"] == "Telugu" and p["updated_at"]
    # only the language changes; name and phone stay
    p2 = client.patch("/api/v1/profile", json={"preferred_language": "hi"}, headers=h).json()
    assert p2["name"] == "Ravi Kumar" and p2["phone"] == "+919876543210" and p2["preferred_language"] == "hi"
    # a new login (sign out and in) sees the saved values; /api/auth/me carries the language for the app shell
    h2 = _login(email)
    assert client.get("/api/v1/profile", headers=h2).json()["name"] == "Ravi Kumar"
    me = client.get("/api/auth/me", headers=h2).json()
    assert me["name"] == "Ravi Kumar" and me["preferred_language"] == "hi"
    # explicit removal of the phone number
    assert client.patch("/api/v1/profile", json={"phone": ""}, headers=h2).json()["phone"] is None


def test_validation_and_protected_fields():
    email, h = _user("valid")
    before = client.get("/api/v1/profile", headers=h).json()
    bad = [{"name": ""}, {"name": " a "}, {"name": "12345"}, {"name": None}, {"phone": "abc"}, {"phone": "12345"},
           {"phone": "1234567890"}, {"phone": "+1234567890123456"}, {"preferred_language": "fr"}, {},
           {"email": "other@example.com"}, {"id": 999}, {"created_at": "2020-01-01T00:00:00"}, {"password": "NewPass#12345"}]
    for body in bad:
        assert client.patch("/api/v1/profile", json=body, headers=h).status_code == 422, body
    after = client.get("/api/v1/profile", headers=h).json()
    assert after == before                      # nothing changed by rejected requests
    for ok in ("9876543210", "+44 20 7946 0958", "(040) 2345-6789"):
        assert client.patch("/api/v1/profile", json={"phone": ok}, headers=h).status_code == 200, ok


def test_profile_picture_upload_replace_and_remove():
    email, h = _user("pic")
    assert client.get("/api/v1/profile/avatar", headers=h).status_code == 404
    r = client.put("/api/v1/profile/avatar", json={"data_url": _png()}, headers=h)
    assert r.status_code == 200, r.text
    assert r.json()["has_avatar"] is True
    img = client.get("/api/v1/profile/avatar", headers=h)
    assert img.status_code == 200 and img.headers["content-type"] == "image/jpeg" and "no-store" in img.headers["cache-control"]
    assert Image.open(io.BytesIO(img.content)).size == (256, 256)
    assert client.put("/api/v1/profile/avatar", json={"data_url": _png(color=(10, 200, 10))}, headers=h).status_code == 200
    for bad in ("data:text/html;base64,PGgxPmhpPC9oMT4=", "data:image/png;base64,bm90IGFuIGltYWdl", "not a data url",
                "data:image/png;base64,%%%"):
        assert client.put("/api/v1/profile/avatar", json={"data_url": bad}, headers=h).status_code == 422, bad
    assert client.get("/api/auth/me", headers=h).json()["avatar_updated_at"]
    assert client.delete("/api/v1/profile/avatar", headers=h).json()["has_avatar"] is False
    assert client.get("/api/v1/profile/avatar", headers=h).status_code == 404


def test_users_cannot_read_or_change_each_other():
    a_email, a = _user("alice", "Alice Owner")
    b_email, b = _user("bob", "Bob Other")
    client.patch("/api/v1/profile", json={"phone": "9123456780"}, headers=a)
    client.put("/api/v1/profile/avatar", json={"data_url": _png()}, headers=a)
    a_id = client.get("/api/v1/profile", headers=a).json()["id"]
    # B's own routes only ever show B
    pb = client.get("/api/v1/profile", headers=b).json()
    assert pb["email"] == b_email and pb["phone"] is None and pb["has_avatar"] is False
    assert client.get("/api/v1/profile/avatar", headers=b).status_code == 404
    client.patch("/api/v1/profile", json={"name": "Bob Changed"}, headers=b)
    assert client.get("/api/v1/profile", headers=a).json()["name"] == "Alice Owner"
    # the older user routes no longer leak other accounts
    assert client.get("/api/v1/users/", headers=b).status_code == 403
    assert client.get(f"/api/v1/users/{a_id}", headers=b).status_code == 403
    assert client.get(f"/api/v1/users/{pb['id']}", headers=b).json()["email"] == b_email
    # and cannot set a password without the current one
    assert client.put("/api/v1/users/me", json={"password": "Hijacked#2026"}, headers=b).status_code == 400
    _login(b_email)                              # old password still works


def test_change_password_needs_current_password_and_ends_old_sessions():
    email, h = _user("pw")
    wrong = client.put("/api/auth/profile", json={"current_password": "WrongPass#1", "new_password": "BrandNew#2026", "new_password_confirmation": "BrandNew#2026"}, headers=h)
    assert wrong.status_code in (400, 401)
    ok = client.put("/api/auth/profile", json={"current_password": PW, "new_password": "BrandNew#2026", "new_password_confirmation": "BrandNew#2026"}, headers=h)
    assert ok.status_code == 200
    assert client.get("/api/v1/profile", headers=h).status_code == 401          # old token ended
    assert client.post("/api/auth/login", json={"email": email, "password": PW}).status_code == 401
    assert client.get("/api/v1/profile", headers=_login(email, "BrandNew#2026")).status_code == 200


def test_sign_in_email_cannot_be_changed_without_verification():
    email, h = _user("mail")
    r = client.put("/api/auth/profile", json={"email": "someone.else@example.com"}, headers=h)
    assert r.status_code == 422 and "cannot be changed" in r.text
    assert client.put("/api/auth/profile", json={"email": email.upper()}, headers=h).status_code == 200   # same address
    # combined with a name change, nothing at all is saved
    client.put("/api/auth/profile", json={"name": "Should Not Save", "email": "x.other@example.com"}, headers=h)
    me = client.get("/api/auth/me", headers=h).json()
    assert me["email"] == email and me["name"] != "Should Not Save"
    _login(email)


def test_every_table_is_covered_by_row_level_security_migration():
    """A new table must switch on RLS in its migration (Supabase exposes the public schema to its API roles)."""
    import importlib.util
    import re
    from pathlib import Path
    from app.database.base import Base
    import app.models  # noqa: F401  (registers every model)
    versions = Path(__file__).resolve().parents[1] / "alembic" / "versions"
    spec = importlib.util.spec_from_file_location("m0005", versions / "0005_lock_public_api_roles.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    covered = set(m.TABLES)
    for f in versions.glob("*.py"):
        covered |= set(re.findall(r'ALTER TABLE (?:public\.)?"?(\w+)"? ENABLE ROW LEVEL SECURITY', f.read_text(encoding="utf-8")))
    missing = set(Base.metadata.tables) - covered
    assert not missing, f"tables without a migration that enables RLS: {sorted(missing)}"
