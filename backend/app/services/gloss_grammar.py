"""Offline, rule-based English for sequences of recognised word-model signs (no external API).

ISL glosses are Topic-Comment: the topic comes first, there is no copula ("is/are") and no article, and time words are separate signs.
Word roles come from the INCLUDE dataset's own folder category of each word (app/ml/word_categories.json: Pronouns, People, Jobs, Places, Adjectives,
Colours, Days_and_Time, Seasons, Greetings, ...). Only patterns below are turned into English; anything else returns None so the caller shows the plain
gloss. The rules only ADD grammar words (is/are/am/was/will be, a/an/the, at/in/on, and); they never add a content word that was not signed.
English only: Telugu/Hindi are not generated here (no verified translations for these words).
"""
import json
from pathlib import Path
from typing import Dict, List, Optional, Tuple

_DATA = json.loads((Path(__file__).resolve().parents[1] / "ml" / "word_categories.json").read_text(encoding="utf-8"))
_CATS: Dict[str, str] = {**_DATA.get("extra_categories", {}), **_DATA["categories"]}     # INCLUDE categories win for shared words
_BY_UPPER = {w.upper(): w for w in _CATS}

DISPLAY = {"big large": "big", "small little": "small", "you (plural)": "you", "Ex. Monsoon": "monsoon", "Store or Shop": "shop",
           "Street or Road": "road", "Race (ethnicity)": "race", "Alright": "All right", "Pleased": "Pleased", "Good Morning": "Good morning"}
PROPER = {"I", "India", "Karnataka", "God", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"}
FAMILY = {"Mother", "Father", "Brother", "Sister", "Grandmother", "Grandfather", "Husband", "Wife", "Son", "Daughter", "Uncle"}
ROOMS = {"Bathroom", "Bedroom", "Kitchen"}
DURATION_NOUNS = {"Hour", "Minute", "Second", "Week", "Month", "Year", "Time", "Season"}
PLURAL_PRON = {"we", "they", "you (plural)"}            # plural noun after these ("We are students")
ARE_PRON = {"we", "they", "you", "you (plural)"}        # take "are"/"were"
TIME_PHRASE = {"Today": "today", "Tomorrow": "tomorrow", "Yesterday": "yesterday", "Morning": "in the morning", "Afternoon": "in the afternoon",
               "Evening": "in the evening", "Night": "at night", "Spring": "in spring", "Summer": "in summer", "Winter": "in winter", "Fall": "in fall",
               "Ex. Monsoon": "in the monsoon"}
QUESTION_GREETINGS = {"How are you", "What is your Name"}
DISPLAY.update({"What is your Name": "What is your name", "Fedup": "fed up", "Maths": "maths"})
MASS = {"Tea", "Vegetables", "Money", "Medicine", "Food", "Soap", "Paper", "Energy", "Maths"}      # no article ("I drink tea")
VERB_FORMS = {  # base: (3rd person, past)
    "Close": ("closes", "closed"), "Come": ("comes", "came"), "Cook": ("cooks", "cooked"), "Cry": ("cries", "cried"), "Drink": ("drinks", "drank"),
    "Give": ("gives", "gave"), "Hug": ("hugs", "hugged"), "Jump": ("jumps", "jumped"), "Pour": ("pours", "poured"), "Switch": ("switches", "switched")}


def _word(token: str) -> Optional[str]:
    return _BY_UPPER.get(token.strip().upper())


def role(w: str) -> str:
    c = _CATS.get(w, "")
    if c == "NoSign":
        return "none"
    if c == "Verbs":
        return "verb"
    if c == "Ailments":
        return "ailment"
    if c == "Adverbs":
        return "adv"
    if c == "Greetings":
        return "greet"
    if c == "Pronouns":
        return "pron"
    if c == "Adjectives" or (c == "Colours" and w != "Colour"):
        return "adj"
    if (c in ("Days_and_Time", "Seasons")) and w not in DURATION_NOUNS:
        return "time"
    if c == "Places" or w in ROOMS:
        return "place"
    if c in ("People", "Jobs", "Animals") and w != "Job":
        return "being"
    return "thing"


def _text(w: str) -> str:
    t = DISPLAY.get(w, w)
    return t if (w in PROPER or t == "I") else t.lower()


def _article(noun: str) -> str:
    return "an" if noun[:1].lower() in "aeiou" else "a"


def _plural(noun: str) -> str:
    if noun.endswith(("s", "sh", "ch", "x")):
        return noun + "es"
    if noun.endswith("y") and noun[-2:-1] not in "aeiou":
        return noun[:-1] + "ies"
    for a, b in (("man", "men"), ("child", "children"), ("person", "people")):
        if noun.endswith(a):
            return noun[: -len(a)] + b
    return noun + "s"


def _subject(w: str) -> Tuple[str, bool]:
    """(English subject, takes are/were?)"""
    r = role(w)
    if r == "pron":
        t = _text(w)
        return t, w.lower() in ARE_PRON
    if w in FAMILY or w in PROPER:
        return _text(w), False
    return "the " + _text(w), False


def _be(subj_word: str, plural: bool, tense: str) -> str:
    if tense == "future":
        return "will be"
    first = subj_word == "I"
    if tense == "past":
        return "were" if plural else "was"
    return "am" if first else ("are" if plural else "is")


def _join(items: List[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _clause(words: List[str]) -> Optional[str]:
    """One clause (no greetings). Returns an English sentence or None if the pattern is not covered."""
    times = [w for w in words if role(w) == "time"]
    rest = [w for w in words if role(w) != "time"]
    tense = "future" if "Tomorrow" in times else ("past" if "Yesterday" in times else "present")
    tail = (" " + " ".join(TIME_PHRASE.get(t, _text(t)) for t in times)) if times else ""
    if not rest:
        return (" ".join(TIME_PHRASE.get(t, _text(t)) for t in times)).capitalize() + "." if times else None
    roles = [role(w) for w in rest]
    if "none" in roles or "adv" in roles:
        return None
    if roles[-1] == "verb" and "verb" not in roles[:-1]:                         # SOV: (SUBJECT) (OBJECT) VERB
        return _verb_clause(rest, roles, tense, tail)
    if len(rest) == 2 and roles[1] == "ailment" and roles[0] in ("pron", "being"):   # MOTHER FEVER -> Mother has a fever.
        subj, plural = _subject(rest[0])
        have = "will have" if tense == "future" else "had" if tense == "past" else ("have" if subj == "I" or plural else "has")
        n = _text(rest[1])
        s = f"{subj} {have} {_article(n)} {n}"
        return s[:1].upper() + s[1:] + tail + "."
    if "verb" in roles or "ailment" in roles[1:]:
        return None
    if len(rest) == 1 and roles[0] == "adj" and times:                        # WINTER COLD -> It is cold in winter.
        return f"It {_be('it', False, tense)} {_text(rest[0])}{tail}."
    if len(rest) == 1:
        if roles[0] in ("adj", "thing", "being", "place", "pron", "ailment") and not times:
            t = _text(rest[0]); return t[:1].upper() + t[1:] + "."
        return None
    head, hr = rest[0], roles[0]
    comment, cr = rest[1:], roles[1:]
    if hr in ("pron", "being", "thing", "place"):
        subj, plural = _subject(head)
        be = _be(subj, plural, tense)
        if all(r == "adj" for r in cr):                                           # MOTHER SICK -> Mother is sick.
            s = f"{subj} {be} {_join([_text(w) for w in comment])}"
        elif len(comment) == 1 and cr[0] == "place" and hr in ("pron", "being"):  # DOCTOR HOSPITAL -> The doctor is at the hospital.
            p = comment[0]
            s = f"{subj} {be} " + (f"in {_text(p)}" if p in PROPER else f"at the {_text(p)}" if p != "House" else "at home")
        elif len(comment) == 1 and cr[0] == "being" and hr in ("pron", "being"):  # YOU STUDENT -> You are a student. MOTHER TEACHER -> Mother is a teacher.
            n = _text(comment[0])
            s = f"{subj} {be} " + (_plural(n) if head.lower() in PLURAL_PRON else f"{_article(n)} {n}")
        elif hr == "thing" and len(comment) == 1 and cr[0] == "adj":
            s = f"{subj} {be} {_text(comment[0])}"
        else:
            return None
        return s[:1].upper() + s[1:] + tail + "."
    if hr == "adj" and len(rest) == 2 and roles[1] in ("thing", "being", "place"):  # EXPENSIVE MEDICINE -> The medicine is expensive.
        subj, plural = _subject(rest[1])
        s = f"{subj} {_be(subj, plural, tense)} {_text(head)}"
        return s[:1].upper() + s[1:] + tail + "."
    return None


def _obj(w: str) -> str:
    t = _text(w)
    if role(w) == "pron":
        return {"I": "me", "he": "him", "she": "her", "we": "us", "they": "them"}.get(w, t)
    if w in MASS or w in FAMILY or w in PROPER:
        return t
    return "the " + t


def _verb_clause(rest: List[str], roles: List[str], tense: str, tail: str) -> Optional[str]:
    verb = rest[-1]
    third, past = VERB_FORMS.get(verb, (verb.lower() + "s", verb.lower() + "ed"))
    before, broles = rest[:-1], roles[:-1]
    if any(r not in ("pron", "being", "thing", "place") for r in broles) or len(before) > 2:
        return None
    if before and broles[0] in ("pron", "being"):
        subj, plural = _subject(before[0])
        objs = before[1:]
        if tense == "future":
            v = "will " + verb.lower()
        elif tense == "past":
            v = past
        else:
            v = verb.lower() if (subj == "I" or plural or before[0].lower() == "you") else third
    else:                                                                          # no subject -> request ("TEA DRINK" -> "Drink tea.")
        subj, objs, v = "", before, verb.lower()
        if tense != "present":
            return None
    if len(objs) > 1:
        return None
    obj = ""
    if objs:
        o = objs[0]
        obj = (" to the " + _text(o)) if (role(o) == "place" and verb == "Come") else (" " + _obj(o))
    s = (f"{subj} {v}{obj}" if subj else f"{v}{obj}").strip()
    return s[:1].upper() + s[1:] + tail + "."


def compose(glosses: List[str]) -> Optional[str]:
    """English for a whole gloss sequence, or None if any part is not covered (the caller then shows the plain gloss)."""
    words = [_word(g) for g in glosses]
    if not words or any(w is None for w in words):
        return None
    sentences, clause = [], []

    def flush() -> bool:
        if clause:
            c = _clause(clause)
            if c is None:
                return False
            sentences.append(c); clause.clear()
        return True

    # Greeting followed by exactly one person: vocative ("THANK YOU DOCTOR" -> "Thank you, doctor.")
    if len(words) == 2 and role(words[0]) == "greet" and words[0] not in QUESTION_GREETINGS and role(words[1]) in ("being", "pron") and words[1] != "I":
        return f"{DISPLAY.get(words[0], words[0])}, {_text(words[1])}."
    for w in words:
        if role(w) == "greet":
            if not flush():
                return None
            t = DISPLAY.get(w, w)
            sentences.append(t + ("?" if w in QUESTION_GREETINGS else "."))
        else:
            clause.append(w)
    if not flush():
        return None
    return " ".join(sentences) if sentences else None
