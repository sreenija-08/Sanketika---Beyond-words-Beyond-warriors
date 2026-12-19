"""ISL Academy: catalog, lesson progress, server-graded quizzes and the progress dashboard (2026-12-18).

- The catalog is built from app/services/academy_content.py, app/data/academy_media.json and app/data/isl_video_catalog.json.
- Quiz questions are generated on the server from (quiz_key, seed, catalog version). The correct answers are never sent
  before submission; on submit the server regenerates the same questions and grades them.
- A submission carries a client-generated attempt_uuid: submitting the same attempt again returns the stored result
  instead of creating a duplicate (unique (user_id, attempt_uuid)).
- Lesson progress reuses lessons + learning_progress; quiz attempts reuse quiz_results; each answer is a quiz_answers row.
"""
import hashlib
import json
import random
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.lesson import Lesson
from app.models.practice import PracticeAttempt
from app.models.progress import LearningProgress
from app.models.quiz import QuizResult
from app.models.quiz_answer import QuizAnswer
from app.services import academy_content as C

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
MODULE_TITLES = {m["key"]: m["title"] for m in C.MODULES}
QUIZ_BY_KEY = {q["key"]: q for q in C.QUIZZES}
STRONG_ACCURACY = 80.0
WEAK_ACCURACY = 60.0
MIN_ANSWERS_FOR_RANKING = 3


class AcademyError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status, self.message = status, message


def _slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def _iso(dt: Optional[datetime]) -> Optional[str]:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


class AcademyCatalog:
    """Read-only lesson catalog. Built once; ~170 lessons."""

    def __init__(self) -> None:
        media = json.loads((DATA_DIR / "academy_media.json").read_text(encoding="utf-8"))
        videos = {v["id"]: v for v in json.loads((DATA_DIR / "isl_video_catalog.json").read_text(encoding="utf-8"))["videos"]}
        self.media, self.videos = media, videos
        self.lessons: List[Dict[str, Any]] = []
        self.unavailable: Dict[str, List[Dict[str, Any]]] = {}
        self._build()
        self.by_slug = {l["slug"]: l for l in self.lessons}
        blob = json.dumps([self.lessons, C.GRAMMAR_QUESTIONS, C.QUIZZES], sort_keys=True).encode("utf-8")
        self.version = hashlib.sha256(blob).hexdigest()[:12]

    # ---- building -------------------------------------------------------------------------------------------
    def _video(self, vid: str) -> Optional[Dict[str, Any]]:
        v = self.videos.get(vid)
        recs = self.media.get("phrase_videos", {}).get(vid)
        if not v or not recs:
            return None
        return {"id": vid, "signed_sentence": v["signed_sentence"], "source": v["source"], "recordings": recs}

    def _add(self, **lesson) -> None:
        lesson.setdefault("category", None)
        lesson.setdefault("category_title", None)
        lesson["order"] = len([l for l in self.lessons if l["module"] == lesson["module"]])
        self.lessons.append(lesson)

    def _build(self) -> None:
        self.unavailable["alphabet"] = []
        for letter in C.LETTERS:
            photos = self.media["letters"].get(letter, [])
            if not photos:
                self.unavailable["alphabet"].append({"label": letter, "category": None, "reason":
                    "ISLAN has no photo of the two-handed form of this letter (only a one-handed variant, which SANKETIKA does not show), so no verified demonstration is available."})
            if photos:
                self._add(slug=f"alphabet-{letter.lower()}", module="alphabet", title=letter, media={"type": "photos", "photos": photos},
                          sources=["islan"], note="Two-handed ISL manual alphabet, photographed from the front. ISLAN gives photos only, so no written handshape description is shown.")
        for n in C.NUMBERS:
            photos = self.media["numbers"].get(n, [])
            if photos:
                self._add(slug=f"number-{n}", module="numbers", title=n, media={"type": "photos", "photos": photos},
                          sources=["islan"], note="ISLAN gives photos only, so no written handshape description is shown.")
        self.unavailable["numbers"] = [dict(u, category=None) for u in C.UNAVAILABLE_NUMBERS]

        self.unavailable["vocabulary"] = []
        for cat in C.VOCABULARY:
            for label, display in cat["words"]:
                m = self.media["words"].get(label)
                if not m:
                    self.unavailable["vocabulary"].append({"label": display, "category": cat["key"], "reason": "No clean recording passed the quality checks."})
                    continue
                self._add(slug=f"vocab-{_slugify(label)}", module="vocabulary", category=cat["key"], category_title=cat["title"], title=display,
                          media={"type": "handmotion", "url": m["url"], "examples": m["examples"]}, sources=m["sources"],
                          note="Real hand movement of dataset signers (hand landmarks only, shown mirrored). Face and body are not shown.")
            for u in cat["unavailable"]:
                entry = {"label": u["label"], "category": cat["key"], "reason": u["reason"]}
                if u.get("phrase_video"):
                    entry["phrase_lesson"] = f"phrase-{_slugify(u['phrase_video'])}"
                    entry["phrase_text"] = self.videos[u["phrase_video"]]["signed_sentence"]
                self.unavailable["vocabulary"].append(entry)

        self.unavailable["phrases"] = []
        for cat in C.PHRASES:
            for vid, gloss in cat["items"]:
                video = self._video(vid)
                if not video:
                    continue
                self._add(slug=f"phrase-{_slugify(vid)}", module="phrases", category=cat["key"], category_title=cat["title"],
                          title=video["signed_sentence"], gloss=gloss, media={"type": "video", "recordings": video["recordings"]},
                          sources=[video["source"]], note="The dataset's own sentence label and gloss. Different signers may sign it differently.")
            for u in cat["unavailable"]:
                entry = {"label": u["label"], "category": cat["key"], "reason": u["reason"]}
                if u.get("related_video"):
                    entry["phrase_lesson"] = f"phrase-{_slugify(u['related_video'])}"
                    entry["phrase_text"] = self.videos[u["related_video"]]["signed_sentence"]
                self.unavailable["phrases"].append(entry)

        for g in C.GRAMMAR:
            examples = []
            for ex in g["examples"]:
                e = {k: ex[k] for k in ("english", "gloss", "source") if k in ex}
                e["exercise"] = bool(ex.get("exercise"))
                if ex.get("video"):
                    video = self._video(ex["video"])
                    if video:
                        e["video"] = video["recordings"][0]
                        e["phrase_lesson"] = f"phrase-{_slugify(ex['video'])}"
                examples.append(e)
            srcs = sorted({p["source"] for p in g["points"] if p.get("source")} | {e["source"] for e in examples})
            self._add(slug=f"grammar-{g['slug']}", module="grammar", title=g["title"], points=g["points"], examples=examples,
                      media={"type": "text"}, sources=srcs, note="")

    # ---- queries --------------------------------------------------------------------------------------------
    def module_lessons(self, module: str) -> List[Dict[str, Any]]:
        return [l for l in self.lessons if l["module"] == module]

    def public(self) -> Dict[str, Any]:
        modules = []
        for m in C.MODULES:
            entry = dict(m)
            if m["key"] in C.LESSON_MODULES:
                entry["lesson_count"] = len(self.module_lessons(m["key"]))
                entry["unavailable_count"] = len(self.unavailable.get(m["key"], []))
            modules.append(entry)
        categories = {
            "vocabulary": [{"key": c["key"], "title": c["title"]} for c in C.VOCABULARY],
            "phrases": [{"key": c["key"], "title": c["title"]} for c in C.PHRASES],
        }
        quizzes = [{"key": q["key"], "title": q["title"], "summary": q["summary"], "question_count": sum(q["plan"].values()),
                    "modules": list(q["plan"].keys())} for q in C.QUIZZES]
        return {"version": self.version, "modules": modules, "lessons": self.lessons, "unavailable": self.unavailable,
                "categories": categories, "sources": C.SOURCES, "quizzes": quizzes, "islrtc_dictionary_url": C.ISLRTC_DICTIONARY_URL}

    # ---- questions ------------------------------------------------------------------------------------------
    def _media_question(self, rng: random.Random, module: str, pool: List[Dict[str, Any]], prompt: str) -> Dict[str, Any]:
        item = rng.choice(pool)
        if module == "vocabulary":
            same = [l for l in pool if l["category"] == item["category"] and l is not item]
            others = [l for l in pool if l["category"] != item["category"]]
            distract = rng.sample(same, min(3, len(same)))
            distract += rng.sample(others, 3 - len(distract))
        else:
            distract = rng.sample([l for l in pool if l is not item], 3)
        options = [item["title"]] + [d["title"] for d in distract]
        rng.shuffle(options)
        if item["media"]["type"] == "photos":
            media = {"type": "photo", "url": rng.choice(item["media"]["photos"])["url"]}
        elif item["media"]["type"] == "handmotion":
            media = {"type": "handmotion", "url": item["media"]["url"], "example": rng.randrange(item["media"]["examples"])}
        else:
            rec = rng.choice(item["media"]["recordings"])
            media = {"type": "video", "url": rec["video_url"], "poster_url": rec["poster_url"]}
        return {"module": module, "item_ref": f"{module}:{item['slug']}", "prompt": prompt, "media": media,
                "options": options, "answer_index": options.index(item["title"])}

    def _grammar_question(self, rng: random.Random, q: Dict[str, Any]) -> Dict[str, Any]:
        order = list(range(len(q["options"])))
        rng.shuffle(order)
        options = [q["options"][i] for i in order]
        return {"module": "grammar", "item_ref": f"grammar:{q['ref']}", "prompt": q["question"], "media": None,
                "options": options, "answer_index": order.index(q["answer"]), "source": q["source"]}

    def generate(self, kind: str, seed: int) -> List[Dict[str, Any]]:
        """kind = a quiz key, or 'practice-<module>' / 'practice-mixed'. Deterministic for (kind, seed, catalog version)."""
        if kind.startswith("practice-"):
            mod = kind[len("practice-"):]
            plan = QUIZ_BY_KEY["mixed"]["plan"] if mod == "mixed" else {mod: 8}
        elif kind in QUIZ_BY_KEY:
            plan = QUIZ_BY_KEY[kind]["plan"]
        else:
            raise AcademyError(404, f"Unknown quiz '{kind}'.")
        rng = random.Random(f"{kind}:{seed}:{self.version}")
        prompts = {"alphabet": "Which letter is being signed?", "numbers": "Which number is being signed?",
                   "vocabulary": "Which word is this hand movement?", "phrases": "Which sentence is signed in this video?"}
        questions: List[Dict[str, Any]] = []
        for module, count in plan.items():
            if module not in prompts and module != "grammar":
                raise AcademyError(404, f"Unknown practice module '{module}'.")
            used = set()
            for _ in range(count):
                for _try in range(20):                     # avoid asking about the same item twice in one quiz
                    if module == "grammar":
                        q = self._grammar_question(rng, rng.choice(C.GRAMMAR_QUESTIONS))
                        key = q["prompt"]
                    else:
                        q = self._media_question(rng, module, self.module_lessons(module), prompts[module])
                        key = q["item_ref"]
                    if key not in used:
                        break
                used.add(key)
                questions.append(q)
        if len(plan) > 1:
            rng.shuffle(questions)
        for i, q in enumerate(questions):
            q["index"] = i
        return questions


catalog = AcademyCatalog()


class AcademyService:
    # ---- lesson progress ------------------------------------------------------------------------------------
    @staticmethod
    def _lesson_row(db: Session, slug: str) -> Lesson:
        lesson = catalog.by_slug[slug]
        row = db.query(Lesson).filter(Lesson.slug == slug).first()
        if row:
            return row
        row = Lesson(slug=slug, title=lesson["title"][:200], category=f"academy:{lesson['module']}",
                     description=f"ISL Academy lesson ({MODULE_TITLES[lesson['module']]})")
        db.add(row)
        try:
            db.commit()
        except IntegrityError:                              # created by a parallel request
            db.rollback()
            row = db.query(Lesson).filter(Lesson.slug == slug).first()
        db.refresh(row)
        return row

    def lesson_statuses(self, db: Session, user_id: int) -> Dict[str, Dict[str, Any]]:
        rows = (db.query(LearningProgress, Lesson.slug).join(Lesson, Lesson.id == LearningProgress.lesson_id)
                .filter(LearningProgress.user_id == user_id, Lesson.slug.isnot(None)).all())
        out = {}
        for p, slug in rows:
            if slug not in catalog.by_slug:
                continue
            status = "completed" if p.completed else (p.status or "in_progress")
            out[slug] = {"status": status, "started_at": _iso(p.started_at), "completed_at": _iso(p.completed_at), "updated_at": _iso(p.updated_at)}
        return out

    def set_lesson_status(self, db: Session, user_id: int, slug: str, status: str) -> Dict[str, Any]:
        if slug not in catalog.by_slug:
            raise AcademyError(404, f"Unknown lesson '{slug}'.")
        if status not in ("in_progress", "completed"):
            raise AcademyError(422, "status must be 'in_progress' or 'completed'.")
        lesson = self._lesson_row(db, slug)
        now = datetime.utcnow()
        p = db.query(LearningProgress).filter(LearningProgress.user_id == user_id, LearningProgress.lesson_id == lesson.id).first()
        if not p:
            p = LearningProgress(user_id=user_id, lesson_id=lesson.id, completion_percentage=0.0, completed=False, started_at=now)
            db.add(p)
        p.started_at = p.started_at or now
        if status == "completed":
            if not p.completed:
                p.completed_at = now
            p.completed, p.completion_percentage = True, 100.0
        else:
            # Opening a lesson never undoes "completed"; only an explicit "mark as not learned" (in_progress + force) would.
            if p.completed and p.status == "completed":
                pass
            else:
                p.completion_percentage = max(p.completion_percentage or 0.0, 1.0)
        p.status = "completed" if p.completed else "in_progress"
        p.updated_at = now
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return self.set_lesson_status(db, user_id, slug, status)
        return self.lesson_statuses(db, user_id)[slug]

    def unmark_lesson(self, db: Session, user_id: int, slug: str) -> Dict[str, Any]:
        """'Mark as not learned': completed -> in progress (the row and its started_at are kept)."""
        if slug not in catalog.by_slug:
            raise AcademyError(404, f"Unknown lesson '{slug}'.")
        lesson = self._lesson_row(db, slug)
        p = db.query(LearningProgress).filter(LearningProgress.user_id == user_id, LearningProgress.lesson_id == lesson.id).first()
        if not p:
            raise AcademyError(404, "This lesson has no progress to change.")
        p.completed, p.completion_percentage, p.status, p.completed_at, p.updated_at = False, 1.0, "in_progress", None, datetime.utcnow()
        db.commit()
        return self.lesson_statuses(db, user_id)[slug]

    # ---- quizzes --------------------------------------------------------------------------------------------
    @staticmethod
    def start_quiz(kind: str, seed: Optional[int] = None, practice: bool = False) -> Dict[str, Any]:
        seed = random.SystemRandom().randrange(1, 2**31) if seed is None else int(seed)
        questions = catalog.generate(kind, seed)
        public = []
        for q in questions:
            item = {k: q[k] for k in ("index", "module", "prompt", "media", "options")}
            if practice:                                    # practice mode explicitly shows the answer
                item["answer_index"] = q["answer_index"]
            public.append(item)
        title = QUIZ_BY_KEY[kind]["title"] if kind in QUIZ_BY_KEY else "Practice"
        return {"quiz_key": kind, "title": title, "seed": seed, "version": catalog.version, "practice": practice, "questions": public}

    def submit_quiz(self, db: Session, user_id: int, quiz_key: str, seed: int, version: str, attempt_uuid: str,
                    answers: List[Optional[int]], started_at: Optional[datetime]) -> Dict[str, Any]:
        if quiz_key not in QUIZ_BY_KEY:
            raise AcademyError(404, f"Unknown quiz '{quiz_key}'.")
        existing = db.query(QuizResult).filter(QuizResult.user_id == user_id, QuizResult.attempt_uuid == attempt_uuid).first()
        if existing:
            return self._with_review(self.attempt_detail(db, user_id, existing.id, duplicate=True), quiz_key, seed, version)
        if version != catalog.version:
            raise AcademyError(409, "The quiz content changed since this quiz started. Please start the quiz again.")
        questions = catalog.generate(quiz_key, seed)
        if len(answers) != len(questions):
            raise AcademyError(422, f"Expected {len(questions)} answers, got {len(answers)}.")
        for a, q in zip(answers, questions):
            if a is not None and not (0 <= a < len(q["options"])):
                raise AcademyError(422, "An answer points to an option that does not exist.")
        correct = sum(1 for a, q in zip(answers, questions) if a == q["answer_index"])
        now = datetime.utcnow()
        if started_at and started_at.tzinfo:
            started_at = started_at.replace(tzinfo=None)    # stored as naive UTC like every other timestamp here
        result = QuizResult(user_id=user_id, quiz_score=float(correct), total_questions=len(questions), submitted_at=now,
                            quiz_key=quiz_key, correct_count=correct, attempt_uuid=attempt_uuid,
                            started_at=started_at if started_at and started_at <= now else None)
        for a, q in zip(answers, questions):
            result.answers.append(QuizAnswer(
                question_index=q["index"], module=q["module"], item_ref=q["item_ref"][:120], prompt=q["prompt"][:300],
                selected_option=q["options"][a][:200] if a is not None else None, correct_option=q["options"][q["answer_index"]][:200],
                is_correct=(a == q["answer_index"])))
        db.add(result)
        try:
            db.commit()
        except IntegrityError:                              # the same attempt was submitted twice at the same moment
            db.rollback()
            existing = db.query(QuizResult).filter(QuizResult.user_id == user_id, QuizResult.attempt_uuid == attempt_uuid).first()
            if not existing:
                raise
            return self._with_review(self.attempt_detail(db, user_id, existing.id, duplicate=True), quiz_key, seed, version)
        return self._with_review(self.attempt_detail(db, user_id, result.id), quiz_key, seed, version)

    @staticmethod
    def _with_review(detail: Dict[str, Any], quiz_key: str, seed: int, version: str) -> Dict[str, Any]:
        """Add media and options for the review screen (stored rows keep texts only). Regenerated from the seed, and
        only when the content version and every stored correct answer still match, so the review never shows wrong media."""
        if version != catalog.version:
            return detail
        questions = catalog.generate(quiz_key, seed)
        rows = detail["answers"]
        if len(rows) != len(questions) or any(r["correct_option"] != q["options"][q["answer_index"]][:200] for r, q in zip(rows, questions)):
            return detail
        for row, q in zip(rows, questions):
            row["media"] = q["media"]
            row["options"] = q["options"]
            sel = row["selected_option"]
            row["selected_index"] = next((i for i, o in enumerate(q["options"]) if sel is not None and o[:200] == sel), None)
            row["correct_index"] = q["answer_index"]
        return detail

    def attempt_detail(self, db: Session, user_id: int, attempt_id: int, duplicate: bool = False) -> Dict[str, Any]:
        r = db.query(QuizResult).filter(QuizResult.id == attempt_id, QuizResult.user_id == user_id).first()
        if not r:
            raise AcademyError(404, "Quiz attempt not found.")       # also for other users' attempts: no existence leak
        out = self._attempt_summary(r)
        out["duplicate"] = duplicate
        out["answers"] = [{"index": a.question_index, "module": a.module, "item_ref": a.item_ref, "prompt": a.prompt,
                           "selected_option": a.selected_option, "correct_option": a.correct_option, "is_correct": a.is_correct}
                          for a in r.answers]
        return out

    @staticmethod
    def _attempt_summary(r: QuizResult) -> Dict[str, Any]:
        correct = int(r.correct_count if r.correct_count is not None else r.quiz_score)
        total = int(r.total_questions)
        return {"id": r.id, "quiz_key": r.quiz_key or "legacy",
                "quiz_title": QUIZ_BY_KEY[r.quiz_key]["title"] if r.quiz_key in QUIZ_BY_KEY else "Earlier Academy quiz",
                "correct": correct, "incorrect": total - correct, "total": total,
                "percent": round(100.0 * correct / total, 1) if total else 0.0,
                "submitted_at": _iso(r.submitted_at), "started_at": _iso(r.started_at)}

    def list_attempts(self, db: Session, user_id: int, quiz_key: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        q = db.query(QuizResult).filter(QuizResult.user_id == user_id)
        if quiz_key:
            q = q.filter(QuizResult.quiz_key == quiz_key)
        return [self._attempt_summary(r) for r in q.order_by(QuizResult.submitted_at.desc(), QuizResult.id.desc()).limit(limit).all()]

    # ---- dashboard ------------------------------------------------------------------------------------------
    def dashboard(self, db: Session, user_id: int) -> Dict[str, Any]:
        statuses = self.lesson_statuses(db, user_id)
        modules = []
        for key in C.LESSON_MODULES:
            slugs = [l["slug"] for l in catalog.module_lessons(key)]
            done = sum(1 for s in slugs if statuses.get(s, {}).get("status") == "completed")
            started = sum(1 for s in slugs if statuses.get(s, {}).get("status") == "in_progress")
            modules.append({"key": key, "title": MODULE_TITLES[key], "total": len(slugs), "completed": done, "in_progress": started,
                            "percent": round(100.0 * done / len(slugs), 1) if slugs else 0.0})
        total = sum(m["total"] for m in modules)
        completed = sum(m["completed"] for m in modules)
        lessons = {"total": total, "completed": completed, "in_progress": sum(m["in_progress"] for m in modules),
                   "remaining": total - completed, "percent": round(100.0 * completed / total, 1) if total else 0.0, "modules": modules}

        results = db.query(QuizResult).filter(QuizResult.user_id == user_id).order_by(QuizResult.submitted_at.asc(), QuizResult.id.asc()).all()
        attempts = [self._attempt_summary(r) for r in results]
        per_quiz = []
        for qz in C.QUIZZES + [{"key": "legacy", "title": "Earlier Academy quiz"}]:
            rows = [a for a in attempts if a["quiz_key"] == qz["key"]]
            if qz["key"] == "legacy" and not rows:
                continue
            c = sum(a["correct"] for a in rows)
            t = sum(a["total"] for a in rows)
            per_quiz.append({
                "key": qz["key"], "title": qz["title"], "attempts": len(rows),
                "latest_percent": rows[-1]["percent"] if rows else None, "latest_at": rows[-1]["submitted_at"] if rows else None,
                "best_percent": max(a["percent"] for a in rows) if rows else None,
                "average_percent": round(sum(a["percent"] for a in rows) / len(rows), 1) if rows else None,
                "correct": c, "incorrect": t - c, "answered": t,
                "accuracy": round(100.0 * c / t, 1) if t else None,
                "history": [{"id": a["id"], "percent": a["percent"], "correct": a["correct"], "total": a["total"], "submitted_at": a["submitted_at"]} for a in rows],
            })
        all_c = sum(a["correct"] for a in attempts)
        all_t = sum(a["total"] for a in attempts)

        answer_rows = (db.query(QuizAnswer.module, QuizAnswer.is_correct, QuizAnswer.item_ref, QuizAnswer.correct_option)
                       .join(QuizResult, QuizResult.id == QuizAnswer.quiz_result_id).filter(QuizResult.user_id == user_id).all())
        mod_acc = []
        for key in C.LESSON_MODULES:
            rows = [r for r in answer_rows if r.module == key]
            c = sum(1 for r in rows if r.is_correct)
            mod_acc.append({"key": key, "title": MODULE_TITLES[key], "answered": len(rows), "correct": c, "incorrect": len(rows) - c,
                            "accuracy": round(100.0 * c / len(rows), 1) if rows else None})
        ranked = [m for m in mod_acc if m["answered"] >= MIN_ANSWERS_FOR_RANKING]
        best = max(ranked, key=lambda m: (m["accuracy"], m["answered"])) if len(ranked) >= 1 else None
        weakest = min(ranked, key=lambda m: (m["accuracy"], -m["answered"])) if len(ranked) >= 2 else None
        if best and weakest and best["key"] == weakest["key"]:
            weakest = None
        missed: Dict[str, Dict[str, Any]] = {}
        for r in answer_rows:
            if not r.is_correct:
                m = missed.setdefault(r.item_ref, {"item_ref": r.item_ref, "answer": r.correct_option, "module": r.module, "times_missed": 0})
                m["times_missed"] += 1
        strengths = [m["title"] for m in ranked if m["accuracy"] >= STRONG_ACCURACY]
        improve = [m["title"] for m in ranked if m["accuracy"] < WEAK_ACCURACY]

        activity = []
        for slug, s in statuses.items():
            l = catalog.by_slug[slug]
            label = f"{MODULE_TITLES[l['module']]}: {l['title']}"
            if s["completed_at"]:
                activity.append({"type": "lesson_completed", "text": f"Completed {label}", "at": s["completed_at"]})
            if s["started_at"]:
                activity.append({"type": "lesson_started", "text": f"Started {label}", "at": s["started_at"]})
        for a in attempts:
            activity.append({"type": "quiz", "text": f"{a['quiz_title']}: {a['correct']}/{a['total']} ({a['percent']}%)", "at": a["submitted_at"], "attempt_id": a["id"]})
        practice = db.query(PracticeAttempt).filter(PracticeAttempt.user_id == user_id).order_by(PracticeAttempt.attempt_date.desc()).all()
        for p in practice[:20]:
            activity.append({"type": "camera_practice", "text": f"Camera practice: the model recognised {p.sign_name} ({round(p.confidence_score * 100)}% confidence)", "at": _iso(p.attempt_date)})
        activity.sort(key=lambda e: e["at"] or "", reverse=True)

        return {
            "lessons": lessons,
            "quizzes": {"attempts": len(attempts), "correct": all_c, "incorrect": all_t - all_c, "answered": all_t,
                        "accuracy": round(100.0 * all_c / all_t, 1) if all_t else None, "per_quiz": per_quiz,
                        "history": list(reversed(attempts))[:50]},
            "module_accuracy": mod_acc,
            "best_module": best, "weakest_module": weakest,
            "strengths": strengths, "needs_improvement": improve,
            "most_missed": sorted(missed.values(), key=lambda m: -m["times_missed"])[:8],
            "not_started_modules": [m["title"] for m in modules if m["completed"] == 0 and m["in_progress"] == 0],
            "camera_practice": {"attempts": len(practice), "distinct_signs": len({p.sign_name for p in practice})},
            "recent_activity": activity[:15],
            "catalog_version": catalog.version,
        }


academy_service = AcademyService()
