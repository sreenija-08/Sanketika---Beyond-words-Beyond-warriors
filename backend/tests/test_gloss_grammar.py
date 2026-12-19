"""Offline rule-based English for word-model glosses: correct sentences for covered patterns, plain gloss otherwise, and never a content word that was not signed."""
import os
import re
import sys

import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.services.gloss_grammar import DISPLAY, compose
from app.services.isl_sentence_decoder import isl_sentence_decoder

GRAMMAR_WORDS = {"have", "has", "had", "to", "is", "am", "are", "was", "were", "will", "be", "a", "an", "the", "at", "in", "on", "and", "it", "home"}


@pytest.mark.parametrize("gloss,english", [
    (["MOTHER", "SICK"], "Mother is sick."),
    (["DOCTOR", "HOSPITAL"], "The doctor is at the hospital."),
    (["YOU", "STUDENT"], "You are a student."),
    (["WE", "STUDENT"], "We are students."),
    (["SON", "SCHOOL", "TOMORROW"], "Son will be at the school tomorrow."),
    (["THEY", "SICK", "YESTERDAY"], "They were sick yesterday."),
    (["MEDICINE", "EXPENSIVE"], "The medicine is expensive."),
    (["WINTER", "COLD"], "It is cold in winter."),
    (["HELLO", "HOW ARE YOU"], "Hello. How are you?"),
    (["GOOD MORNING", "I", "TEACHER"], "Good morning. I am a teacher."),
    (["FATHER", "OLD", "SICK"], "Father is old and sick."),
    (["HOUSE", "BIG LARGE"], "The house is big."),
    (["MOTHER", "TEACHER"], "Mother is a teacher."),
    (["THANK YOU", "DOCTOR"], "Thank you, doctor."),
    (["HELLO", "FRIEND"], "Hello, friend."),
    (["CAR", "RED"], "The car is red."),
    (["I", "TEA", "DRINK"], "I drink tea."),
    (["MOTHER", "VEGETABLES", "COOK"], "Mother cooks vegetables."),
    (["TEA", "DRINK"], "Drink tea."),
    (["HE", "SCHOOL", "COME", "TOMORROW"], "He will come to the school tomorrow."),
    (["THEY", "JUMP", "YESTERDAY"], "They jumped yesterday."),
    (["I", "FEVER"], "I have a fever."),
    (["HELLO", "WHAT IS YOUR NAME", "FEVER"], "Hello. What is your name? Fever."),
    (["MOTHER", "INJURY"], "Mother has an injury."),
    (["DOOR", "CLOSE"], "Close the door."),
    (["HELLO", "WHAT IS YOUR NAME"], "Hello. What is your name?"),
    (["I", "KARNATAKA"], "I am in Karnataka."),
    (["UNCLE", "WRITER"], "Uncle is a writer."),
])
def test_covered_patterns(gloss, english):
    assert compose(gloss) == english
    assert isl_sentence_decoder.decode(gloss).sentence == english


def test_uncovered_pattern_shows_plain_gloss_not_a_guess():
    assert compose(["MOTHER", "TELEPHONE"]) is None
    r = isl_sentence_decoder.decode(["MOTHER", "TELEPHONE"])
    assert r.grammar_matched is False and r.sentence.startswith("ISL Gloss:")


def test_unknown_token_is_not_composed():
    assert compose(["MOTHER", "SPACESHIP"]) is None
    assert compose(["STILL"]) is None


@pytest.mark.parametrize("gloss", [["I", "TEA", "DRINK"], ["MOTHER", "INJURY"], ["MOTHER", "SICK"], ["DOCTOR", "HOSPITAL"], ["WE", "STUDENT"], ["SON", "SCHOOL", "TOMORROW"], ["WINTER", "COLD"],
                                   ["GOOD MORNING", "I", "TEACHER"], ["FATHER", "OLD", "SICK"]])
def test_only_grammar_words_are_added(gloss):
    signed = set()
    for g in gloss:
        for w in re.findall(r"[a-z]+", DISPLAY.get(g.title(), g).lower()):
            signed |= {w, w + "s", w + "es"}
    out = set(re.findall(r"[a-z]+", compose(gloss).lower()))
    assert out - signed - GRAMMAR_WORDS == set()
