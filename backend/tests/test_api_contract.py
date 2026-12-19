"""Frontend/backend contract + security checks (isolated SQLite DB from conftest; no Gemini, no Supabase).

1. Every endpoint the React app calls (parsed from frontend/src/services/api.js) exists in the backend's OpenAPI schema with that HTTP method.
2. Protected routes reject missing, garbage, tampered, alg=none and expired tokens.
3. Passwords are stored as bcrypt hashes, never as plain text.
4. CORS answers localhost origins and refuses unknown origins.
5. One recognised request records exactly one practice attempt, and signed-out requests record none.
"""
import base64
import json
import os
import re
import sys
import time
from datetime import timedelta

from fastapi.testclient import TestClient

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.core.security import create_access_token
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import app
from app.models.practice import PracticeAttempt
from app.models.user import User
from app.services.alphabet_service import alphabet_service

client = TestClient(app)
API_JS = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "src", "services", "api.js"))
PW = "ContractPass#2026"


def _frontend_calls():
    """(method, path) pairs from api.js. Method defaults to GET unless the call's options block says otherwise."""
    src = open(API_JS, encoding="utf-8").read()
    calls = set()
    for m in re.finditer(r"\$\{API_BASE_URL\}(/api/[^`'\"?]*)", src):
        path = re.sub(r"\$\{[^}]+\}", "{p}", m.group(1))
        window = src[m.end(): m.end() + 260]
        meth = re.search(r"method:\s*'(GET|POST|PUT|DELETE|PATCH)'", window)
        calls.add((meth.group(1) if meth else "GET", path))
    return calls


def _spec_matches(spec_paths, method, path):
    for sp, ops in spec_paths.items():
        if method.lower() not in ops:
            continue
        if re.fullmatch(re.sub(r"\{[^}]+\}", "[^/]+", sp), path.replace("{p}", "x")):
            return True
    return False


def test_every_frontend_api_call_exists_in_the_backend():
    calls = _frontend_calls()
    assert len(calls) >= 20, f"parser found only {len(calls)} calls; api.js layout changed?"
    spec_paths = app.openapi()["paths"]
    missing = sorted(c for c in calls if not _spec_matches(spec_paths, *c))
    assert not missing, f"frontend calls with no matching backend route: {missing}"


def _register_login(email):
    assert client.post("/api/auth/register", json={"name": "Contract Tester", "email": email, "password": PW, "password_confirmation": PW}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": PW})
    assert r.status_code == 200
    return r.json()["access_token"]


def _forge(token, mutate_header=None, drop_sig=False, tamper_payload=False):
    h, p, s = token.split(".")
    pad = lambda x: x + "=" * (-len(x) % 4)
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip("=")
    if mutate_header:
        h = enc(mutate_header)
    if tamper_payload:
        payload = json.loads(base64.urlsafe_b64decode(pad(p)))
        payload["sub"] = "999999"
        p = enc(payload)
    return f"{h}.{p}." if drop_sig else f"{h}.{p}.{s}"


PROTECTED = [
    ("GET", "/api/auth/me"),
    ("GET", "/api/auth/profile"),
    ("GET", "/api/v1/progress/summary"),
    ("GET", "/api/v1/quizzes/results/me"),
    ("GET", "/api/v1/practice/attempts/me"),
]


def test_protected_routes_reject_bad_tokens_and_accept_good_ones():
    Base.metadata.create_all(bind=engine)
    email = f"contract_{int(time.time() * 1000)}@sanketika.ai"
    try:
        good = _register_login(email)
        expired = create_access_token(subject="1", expires_delta=timedelta(minutes=-5))
        bad_tokens = {
            "none": None,
            "garbage": "not.a.jwt",
            "tampered_payload": _forge(good, tamper_payload=True),
            "alg_none_unsigned": _forge(good, mutate_header={"alg": "none", "typ": "JWT"}, drop_sig=True),
            "expired": expired,
        }
        for method, path in PROTECTED:
            ok = client.request(method, path, headers={"Authorization": f"Bearer {good}"})
            assert ok.status_code == 200, (path, ok.status_code)
            for label, tok in bad_tokens.items():
                hdr = {"Authorization": f"Bearer {tok}"} if tok else {}
                code = client.request(method, path, headers=hdr).status_code
                assert code in (401, 403), f"{path} accepted a {label} token ({code})"
    finally:
        _cleanup(email)


def test_passwords_are_stored_as_bcrypt_hashes():
    Base.metadata.create_all(bind=engine)
    email = f"contract_hash_{int(time.time() * 1000)}@sanketika.ai"
    try:
        _register_login(email)
        db = SessionLocal()
        try:
            stored = db.query(User).filter(User.email == email).one().password_hash
        finally:
            db.close()
        assert stored != PW and PW not in stored
        assert stored.startswith(("$2a$", "$2b$", "$2y$")), "expected a bcrypt hash"
    finally:
        _cleanup(email)


def test_cors_allows_local_frontend_and_refuses_unknown_origins():
    ok = client.options("/api/auth/login", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "http://localhost:3000"
    evil = client.options("/api/auth/login", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in evil.headers
    assert client.options("/api/auth/login", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST"}).headers.get("access-control-allow-origin") != "*"


def test_one_recognised_request_records_exactly_one_attempt(monkeypatch):
    Base.metadata.create_all(bind=engine)
    email = f"contract_attempt_{int(time.time() * 1000)}@sanketika.ai"
    fake = {"status": "recognized", "sign": "B", "confidence": 0.9, "threshold": 0.5, "top": [], "left_hand_detected": False, "right_hand_detected": True}
    monkeypatch.setattr(alphabet_service, "predict", lambda *a, **k: dict(fake))
    hand = [{"x": 0.5, "y": 0.5, "z": 0.0}] * 21
    try:
        h = {"Authorization": f"Bearer {_register_login(email)}"}
        assert client.get("/api/v1/practice/attempts/me", headers=h).json() == []
        client.post("/api/predict-alphabet", json={"right_hand": hand})                    # signed out: nothing recorded
        assert client.get("/api/v1/practice/attempts/me", headers=h).json() == []
        assert client.post("/api/predict-alphabet", json={"right_hand": hand}, headers=h).status_code == 200
        mine = client.get("/api/v1/practice/attempts/me", headers=h).json()
        assert len(mine) == 1 and mine[0]["sign_name"] == "B"
        fake["status"] = "low_confidence"                                                  # not recognised: not recorded
        client.post("/api/predict-alphabet", json={"right_hand": hand}, headers=h)
        assert len(client.get("/api/v1/practice/attempts/me", headers=h).json()) == 1
    finally:
        _cleanup(email)


def _cleanup(email):
    db = SessionLocal()
    try:
        for u in db.query(User).filter(User.email == email).all():
            db.query(PracticeAttempt).filter(PracticeAttempt.user_id == u.id).delete()
            db.delete(u)
        db.commit()
    finally:
        db.close()


def test_ai_history_is_private_to_each_user():
    """Regression: signed-out callers used to receive the newest AI chats of ALL users from /ai-assistant/history."""
    Base.metadata.create_all(bind=engine)
    a_mail = f"contract_hist_a_{int(time.time() * 1000)}@sanketika.ai"
    b_mail = a_mail.replace("hist_a_", "hist_b_")
    try:
        a = {"Authorization": f"Bearer {_register_login(a_mail)}"}
        b = {"Authorization": f"Bearer {_register_login(b_mail)}"}
        assert client.post("/api/ai-assistant/ask-ai", json={"query": "How do you sign HELP in an emergency?"}, headers=a).status_code == 200
        mine = client.get("/api/ai-assistant/history?limit=10", headers=a).json()
        assert mine["total"] >= 1
        assert client.get("/api/ai-assistant/history?limit=10", headers=b).json() == {"total": 0, "history": []}
        assert client.get("/api/ai-assistant/history?limit=10").json() == {"total": 0, "history": []}
        assert client.get("/api/ai-assistant/history?limit=10", headers={"Authorization": "Bearer garbage"}).json() == {"total": 0, "history": []}
    finally:
        db = SessionLocal()
        try:
            from app.models.conversation import ConversationHistory
            for u in db.query(User).filter(User.email.in_([a_mail, b_mail])).all():
                db.query(ConversationHistory).filter(ConversationHistory.user_id == u.id).delete()
        finally:
            db.close()
        _cleanup(a_mail)
        _cleanup(b_mail)
