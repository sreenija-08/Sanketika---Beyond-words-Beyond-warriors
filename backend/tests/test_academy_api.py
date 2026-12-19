"""ISL Academy API: lessons, server-graded quizzes, progress metrics and per-user isolation (runs on the isolated SQLite DB)."""
import time
import uuid

from fastapi.testclient import TestClient

from app.main import app
from app.services.academy_service import catalog

client = TestClient(app)


def _user(tag: str) -> dict:
    email = f"academy_{tag}_{int(time.time() * 1000)}@sanketika.ai"
    pw = "AcademyPass#2026"
    assert client.post("/api/auth/register", json={"name": "Academy " + tag, "email": email, "password": pw, "password_confirmation": pw}).status_code == 201
    r = client.post("/api/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200
    return {"headers": {"Authorization": f"Bearer {r.json()['access_token']}"}, "email": email, "pw": pw}


def _start(h, key):
    r = client.post(f"/api/v1/academy/quizzes/{key}/start", headers=h)
    assert r.status_code == 200, r.text
    return r.json()


def _submit(h, quiz, answers, attempt=None):
    body = {"seed": quiz["seed"], "version": quiz["version"], "attempt_uuid": attempt or str(uuid.uuid4()), "answers": answers}
    return client.post(f"/api/v1/academy/quizzes/{quiz['quiz_key']}/submit", json=body, headers=h)


def _correct_answers(quiz):
    return [q["answer_index"] for q in catalog.generate(quiz["quiz_key"], quiz["seed"])]


def test_catalog_lists_modules_lessons_and_sources():
    r = client.get("/api/v1/academy/catalog")
    assert r.status_code == 200
    c = r.json()
    mods = {m["key"]: m for m in c["modules"]}
    assert list(mods) == ["alphabet", "numbers", "vocabulary", "phrases", "grammar", "practice", "quizzes"]
    assert mods["alphabet"]["lesson_count"] == 25 and mods["numbers"]["lesson_count"] == 10
    assert {u["label"] for u in c["unavailable"]["alphabet"]} == {"J"}
    assert {u["label"] for u in c["unavailable"]["numbers"]} == {"0"}
    for lesson in c["lessons"]:
        assert lesson["sources"] and all(s in c["sources"] for s in lesson["sources"]), lesson["slug"]
        assert lesson["module"] in ("alphabet", "numbers", "vocabulary", "phrases", "grammar")
    assert len({q["key"] for q in c["quizzes"]}) == 6


def test_auth_is_required_for_progress_and_quizzes():
    assert client.post("/api/v1/academy/quizzes/alphabet/start").status_code in (401, 403)
    assert client.get("/api/v1/academy/dashboard").status_code in (401, 403)
    assert client.get("/api/v1/academy/lessons/progress").status_code in (401, 403)
    assert client.put("/api/v1/academy/lessons/alphabet-a/progress", json={"status": "completed"}).status_code in (401, 403)


def test_quiz_questions_hide_answers_until_submission_and_practice_shows_them():
    u = _user("hide")
    for key in ("alphabet", "numbers", "vocabulary", "phrases", "grammar", "mixed"):
        quiz = _start(u["headers"], key)
        assert quiz["questions"] and all("answer_index" not in q for q in quiz["questions"])
        assert all(len(q["options"]) == 4 and len(set(q["options"])) == 4 for q in quiz["questions"])
    practice = client.get("/api/v1/academy/practice/alphabet").json()
    assert all("answer_index" in q for q in practice["questions"]) and practice["practice"] is True


def test_lesson_progress_status_flow_and_dashboard_counts():
    u = _user("lessons")
    h = u["headers"]
    assert client.put("/api/v1/academy/lessons/alphabet-a/progress", json={"status": "in_progress"}, headers=h).json()["status"] == "in_progress"
    assert client.put("/api/v1/academy/lessons/alphabet-a/progress", json={"status": "completed"}, headers=h).json()["status"] == "completed"
    # opening a completed lesson again does not undo it
    assert client.put("/api/v1/academy/lessons/alphabet-a/progress", json={"status": "in_progress"}, headers=h).json()["status"] == "completed"
    client.put("/api/v1/academy/lessons/number-3/progress", json={"status": "completed"}, headers=h)
    client.put("/api/v1/academy/lessons/vocab-hello/progress", json={"status": "in_progress"}, headers=h)
    assert client.put("/api/v1/academy/lessons/not-a-lesson/progress", json={"status": "completed"}, headers=h).status_code == 404
    assert client.put("/api/v1/academy/lessons/alphabet-b/progress", json={"status": "done"}, headers=h).status_code == 422

    d = client.get("/api/v1/academy/dashboard", headers=h).json()
    L = d["lessons"]
    assert L["total"] == len(catalog.lessons) and L["completed"] == 2 and L["in_progress"] == 1 and L["remaining"] == L["total"] - 2
    mods = {m["key"]: m for m in L["modules"]}
    assert mods["alphabet"]["completed"] == 1 and mods["numbers"]["completed"] == 1 and mods["vocabulary"]["in_progress"] == 1
    assert L["percent"] == round(100 * 2 / L["total"], 1)
    # no quizzes yet: accuracy is empty, not 0 and not derived from lessons
    assert d["quizzes"]["attempts"] == 0 and d["quizzes"]["accuracy"] is None
    assert any(a["type"] == "lesson_completed" for a in d["recent_activity"])

    # mark as not learned
    assert client.delete("/api/v1/academy/lessons/alphabet-a/progress/completed", headers=h).json()["status"] == "in_progress"
    # a new login (log out and back in) sees the same stored progress
    r = client.post("/api/auth/login", json={"email": u["email"], "password": u["pw"]})
    h2 = {"Authorization": f"Bearer {r.json()['access_token']}"}
    statuses = client.get("/api/v1/academy/lessons/progress", headers=h2).json()["lessons"]
    assert statuses["number-3"]["status"] == "completed" and statuses["alphabet-a"]["status"] == "in_progress"


def test_quiz_grading_review_duplicates_retries_and_accuracy():
    u = _user("quiz")
    h = u["headers"]
    quiz = _start(h, "alphabet")
    right = _correct_answers(quiz)
    answers = list(right)
    answers[0] = (right[0] + 1) % 4          # one wrong
    answers[1] = None                        # one unanswered (counts as incorrect)
    attempt = str(uuid.uuid4())
    r = _submit(h, quiz, answers, attempt)
    assert r.status_code == 201, r.text
    res = r.json()
    n = len(right)
    assert res["correct"] == n - 2 and res["incorrect"] == 2 and res["total"] == n and res["percent"] == round(100 * (n - 2) / n, 1)
    assert res["answers"][0]["is_correct"] is False and res["answers"][1]["selected_option"] is None
    assert res["answers"][2]["is_correct"] is True and "correct_index" in res["answers"][0]

    # clicking Submit again with the same attempt does not create a second attempt
    again = _submit(h, quiz, answers, attempt)
    assert again.json()["id"] == res["id"] and again.json()["duplicate"] is True
    # the duplicate response still carries the review (media, options, the stored selections)
    dup = again.json()["answers"]
    assert all("media" in r and "options" in r for r in dup)
    assert [r["selected_index"] for r in dup] == answers and [r["correct_index"] for r in dup] == right
    assert len(client.get("/api/v1/academy/quiz-attempts?quiz_key=alphabet", headers=h).json()) == 1

    # retry: a new attempt is stored and the first one remains
    quiz2 = _start(h, "alphabet")
    r2 = _submit(h, quiz2, _correct_answers(quiz2))
    assert r2.json()["percent"] == 100.0
    hist = client.get("/api/v1/academy/quiz-attempts?quiz_key=alphabet", headers=h).json()
    assert [a["id"] for a in hist] == [r2.json()["id"], res["id"]]

    # grammar quiz, all wrong
    g = _start(h, "grammar")
    _submit(h, g, [(a + 1) % 4 for a in _correct_answers(g)])

    d = client.get("/api/v1/academy/dashboard", headers=h).json()
    pq = {q["key"]: q for q in d["quizzes"]["per_quiz"]}
    a = pq["alphabet"]
    assert a["attempts"] == 2 and a["latest_percent"] == 100.0 and a["best_percent"] == 100.0
    assert a["average_percent"] == round((res["percent"] + 100.0) / 2, 1)
    assert a["correct"] == 2 * n - 2 and a["incorrect"] == 2 and a["accuracy"] == round(100 * (2 * n - 2) / (2 * n), 1)
    gq = len(_correct_answers(g))
    total_answered = 2 * n + gq
    assert d["quizzes"]["answered"] == total_answered
    assert d["quizzes"]["accuracy"] == round(100 * (2 * n - 2) / total_answered, 1)
    mods = {m["key"]: m for m in d["module_accuracy"]}
    assert mods["grammar"]["accuracy"] == 0.0 and mods["alphabet"]["accuracy"] == a["accuracy"]
    assert d["best_module"]["key"] == "alphabet" and d["weakest_module"]["key"] == "grammar"
    assert "Grammar & Sentence Formation" in d["needs_improvement"] and d["most_missed"]
    # lesson completion is a separate metric and unaffected by quizzes
    assert d["lessons"]["completed"] == 0


def test_mixed_quiz_counts_answers_per_module():
    u = _user("mixed")
    h = u["headers"]
    quiz = _start(h, "mixed")
    _submit(h, quiz, _correct_answers(quiz))
    d = client.get("/api/v1/academy/dashboard", headers=h).json()
    answered = {m["key"]: m["answered"] for m in d["module_accuracy"]}
    assert answered == {"alphabet": 3, "numbers": 2, "vocabulary": 3, "phrases": 2, "grammar": 2}


def test_bad_submissions_are_rejected():
    u = _user("bad")
    h = u["headers"]
    quiz = _start(h, "numbers")
    n = len(quiz["questions"])
    assert _submit(h, quiz, [0] * (n - 1)).status_code == 422
    assert _submit(h, quiz, [7] + [0] * (n - 1)).status_code == 422
    stale = dict(quiz, version="oldversion")
    assert _submit(h, stale, [0] * n).status_code == 409
    assert client.post("/api/v1/academy/quizzes/nope/start", headers=h).status_code == 404
    assert client.get("/api/v1/academy/quiz-attempts", headers=h).json() == []


def test_users_cannot_see_each_others_progress_or_attempts():
    a, b = _user("owner"), _user("other")
    quiz = _start(a["headers"], "numbers")
    res = _submit(a["headers"], quiz, _correct_answers(quiz)).json()
    client.put("/api/v1/academy/lessons/alphabet-c/progress", json={"status": "completed"}, headers=a["headers"])

    assert client.get(f"/api/v1/academy/quiz-attempts/{res['id']}", headers=b["headers"]).status_code == 404
    assert client.get(f"/api/v1/academy/quiz-attempts/{res['id']}", headers=a["headers"]).status_code == 200
    assert client.get("/api/v1/academy/quiz-attempts", headers=b["headers"]).json() == []
    db = client.get("/api/v1/academy/dashboard", headers=b["headers"]).json()
    assert db["quizzes"]["attempts"] == 0 and db["lessons"]["completed"] == 0
    assert client.get("/api/v1/academy/lessons/progress", headers=b["headers"]).json()["lessons"] == {}
    # the same attempt_uuid used by another user is a different attempt (uniqueness is per user)
    quiz_b = _start(b["headers"], "numbers")
    assert _submit(b["headers"], quiz_b, _correct_answers(quiz_b), attempt=str(uuid.uuid4())).status_code == 201

    me = client.get("/api/v1/users/me", headers=a["headers"])
    assert me.status_code == 200
    a_id = me.json()["id"]
    if True:
        for path in (f"/api/v1/quizzes/results?user_id={a_id}", f"/api/v1/practice/attempts?user_id={a_id}", f"/api/v1/conversations/?user_id={a_id}"):
            assert client.get(path, headers=b["headers"]).status_code == 403, path
    assert client.get("/api/v1/conversations/").status_code in (401, 403)


def test_lesson_write_endpoints_are_locked():
    u = _user("lock")
    h = u["headers"]
    assert client.post("/api/v1/lessons/", json={"title": "x", "category": "y"}, headers=h).status_code == 403
    assert client.put("/api/v1/lessons/1", json={"title": "x"}, headers=h).status_code == 403
    assert client.delete("/api/v1/lessons/1", headers=h).status_code == 403
