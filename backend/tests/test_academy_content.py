"""The ISL Academy and Mitra's notes must teach only from sources that exist in the project.

The frontend has no test runner, so these checks read the Academy catalog and the page sources directly."""
from pathlib import Path

from app.services import academy_content as C
from app.services.academy_service import catalog
from app.services.rag_knowledge_service import ISL_KNOWLEDGE_BASE

ROOT = Path(__file__).resolve().parents[2]
PUBLIC = ROOT / "frontend/public"
PAGES = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "frontend/src/components/academy").glob("*.jsx"))
CONTENT = (ROOT / "backend/app/services/academy_content.py").read_text(encoding="utf-8")
APP = (ROOT / "frontend/src/App.jsx").read_text(encoding="utf-8")

# Phrases from the old flashcard / note descriptions that matched American Sign Language signs.
ASL_PHRASES = ["radial artery", "'W' handshape", "thumb upright", "thumb pointing upward placed flat",
               "fingertips gently to your chin", "touches fingertips gently to the chin"]


def _file(url: str) -> Path:
    assert url.startswith("/"), url
    return PUBLIC / url.lstrip("/")


def test_academy_has_no_handshape_instructions():
    for text in (PAGES, CONTENT):
        assert "Execution Instructions" not in text
        for phrase in ASL_PHRASES:
            assert phrase.lower() not in text.lower()
    assert "<IslAcademy" not in APP, "the old flashcard page must not be routed any more"


def test_every_lesson_is_sourced_and_its_media_exists():
    allowed = {"alphabet": {"islan"}, "numbers": {"islan"}, "vocabulary": {"include", "isl60"},
               "phrases": {"isl_csltr", "islvt"}, "grammar": set(C.SOURCES)}
    for lesson in catalog.lessons:
        m, media = lesson["module"], lesson["media"]
        assert lesson["sources"] and set(lesson["sources"]) <= allowed[m], lesson["slug"]
        if media["type"] == "photos":
            assert media["photos"], lesson["slug"]
            for ph in media["photos"]:
                assert ph["source"] == "islan" and _file(ph["url"]).exists(), lesson["slug"]
        elif media["type"] == "handmotion":
            assert _file(media["url"]).exists() and media["examples"] >= 1, lesson["slug"]
        elif media["type"] == "video":
            assert media["recordings"], lesson["slug"]
            for r in media["recordings"]:
                assert _file(r["video_url"]).exists() and _file(r["poster_url"]).exists(), lesson["slug"]
        else:
            assert m == "grammar" and media["type"] == "text", lesson["slug"]
        for ex in lesson.get("examples") or []:
            if ex.get("video"):
                assert _file(ex["video"]["video_url"]).exists(), lesson["slug"]
    assert {l["module"] for l in catalog.lessons} == {"alphabet", "numbers", "vocabulary", "phrases", "grammar"}


def test_unavailable_items_have_no_media_and_say_why():
    labels = {(m, u["label"]) for m, items in catalog.unavailable.items() for u in items}
    assert ("alphabet", "J") in labels and ("numbers", "0") in labels
    lesson_titles = {(l["module"], l["title"]) for l in catalog.lessons}
    for m, items in catalog.unavailable.items():
        for u in items:
            assert u["reason"] and (m, u["label"]) not in lesson_titles, (m, u["label"])


def test_grammar_points_are_sourced_or_labelled_as_observations():
    for lesson in catalog.module_lessons("grammar"):
        for p in lesson["points"]:
            assert p["kind"] in ("sourced", "observed", "note")
            if p["kind"] != "note":
                assert p["source"] in C.SOURCES, lesson["slug"]


def test_mitra_notes_no_longer_carry_the_asl_descriptions():
    text = "\n".join(d["content"] for d in ISL_KNOWLEDGE_BASE).lower()
    for phrase in ASL_PHRASES:
        if phrase != "thumb upright":          # also used by the (unverified) number-10 note, not an Academy word
            assert phrase.lower() not in text
    for word in ["DOCTOR", "HELP (Madad)", "WATER (Paani)", "THANK YOU (Dhanyavaad)"]:
        line = next(l for l in "\n".join(d["content"] for d in ISL_KNOWLEDGE_BASE).split("\n") if word in l)
        assert "no checked ISL description" in line
