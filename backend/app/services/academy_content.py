"""ISL Academy content definitions (2026-12-18).

Rules this file follows (owner's instructions):
- Every lesson shows a real ISL recording from a named dataset, or says plainly that no recording is available.
- No handshape / palm / movement descriptions are written anywhere: none of our sources describes them in words,
  and the old hand-written descriptions matched American Sign Language signs.
- Grammar statements are either taken from a cited source or shown as "observed in dataset glosses" (not as rules).

Media files (photos, hand-movement data) are produced by scripts/build_academy_content.py from datasets already on
this machine and listed in app/data/academy_media.json. Sentence videos are the Scenario Assist clips
(app/data/isl_video_catalog.json).
"""
from typing import Dict, List

SOURCES: Dict[str, Dict[str, str]] = {
    "islan": {
        "name": "ISLAN dataset",
        "title": "ISLAN: Indian Sign Language alphabet and numbers, multi-signer images",
        "publisher": "Mendeley Data",
        "url": "https://doi.org/10.17632/rc349j45m5.1",
        "license": "CC BY 4.0",
        "note": "Photos of 6 signers. SANKETIKA shows the two-handed alphabet photos, resized; the signing is unedited.",
    },
    "include": {
        "name": "INCLUDE dataset (AI4Bharat)",
        "title": "INCLUDE: A Large Scale Dataset for Indian Sign Language Recognition",
        "publisher": "Zenodo",
        "url": "https://zenodo.org/records/4010759",
        "license": "CC BY 4.0",
        "note": "Hand movement only: MediaPipe hand landmarks extracted by SANKETIKA from the dataset videos. Face and body are not shown.",
    },
    "isl60": {
        "name": "Indian Sign Language Video Dataset (Kaggle)",
        "title": "prasadshet/indian-sign-language-video-dataset",
        "publisher": "Kaggle",
        "url": "https://www.kaggle.com/datasets/prasadshet/indian-sign-language-video-dataset",
        "license": "MIT",
        "note": "Community dataset; the signers' background is not documented. Hand movement only (MediaPipe landmarks).",
    },
    "isl_csltr": {
        "name": "ISL-CSLTR corpus",
        "title": "ISL-CSLTR: Indian Sign Language Dataset for Continuous Sign Language Translation and Recognition",
        "publisher": "Mendeley Data (Elakkiya R & Natarajan B, SASTRA Deemed University)",
        "url": "https://doi.org/10.17632/kcmpdxky7p.1",
        "license": "CC BY 4.0",
        "note": "Recorded with native signers of Navajeevan Residential School for the Deaf and SASTRA student volunteers. Re-encoded to 480p, audio removed.",
    },
    "islvt": {
        "name": "ISLVT dataset",
        "title": "Indian Sign Language Video and Text dataset for sentences (ISLVT)",
        "publisher": "Mendeley Data (Waghmare & Deshpande, Cummins College of Engineering for Women)",
        "url": "https://doi.org/10.17632/98mzk82wbb.1",
        "license": "CC BY 4.0",
        "note": "One professional ISL signer. Glosses are the dataset authors' written word-by-word labels.",
    },
    "wikipedia_ipsl": {
        "name": "Wikipedia: Indo-Pakistani Sign Language",
        "title": "Indo-Pakistani Sign Language",
        "publisher": "Wikipedia (read 18 Dec 2026)",
        "url": "https://en.wikipedia.org/wiki/Indo-Pakistani_Sign_Language",
        "license": "CC BY-SA 4.0 (summarised, not copied)",
        "note": "Encyclopedia summary of published linguistic research on ISL.",
    },
    "islrtc": {
        "name": "ISLRTC",
        "title": "Indian Sign Language Research and Training Centre",
        "publisher": "Government of India (DEPwD)",
        "url": "https://islrtc.nic.in/",
        "license": "",
        "note": "Official ISL dictionary: https://divyangjan.depwd.gov.in/islrtc/ (not reachable from this machine during development, so no ISLRTC images are bundled).",
    },
}

ISLRTC_DICTIONARY_URL = "https://divyangjan.depwd.gov.in/islrtc/"

MODULES: List[Dict[str, str]] = [
    {"key": "alphabet", "title": "ISL Alphabet", "summary": "Letters A–Z of the two-handed ISL manual alphabet, with photos of real signers.", "kind": "lessons"},
    {"key": "numbers", "title": "Numbers", "summary": "Numbers 1–10 with photos of real signers.", "kind": "lessons"},
    {"key": "vocabulary", "title": "Everyday Vocabulary", "summary": "Words in 9 categories, each with the real hand movement of dataset signers.", "kind": "lessons"},
    {"key": "phrases", "title": "Common Phrases", "summary": "Everyday sentences with real ISL videos and their dataset glosses.", "kind": "lessons"},
    {"key": "grammar", "title": "Grammar & Sentence Formation", "summary": "Word order, questions, negation, time, face and space, from cited sources.", "kind": "lessons"},
    {"key": "practice", "title": "Practice", "summary": "Self-check exercises plus camera practice with the real recognition model.", "kind": "practice"},
    {"key": "quizzes", "title": "Quizzes", "summary": "Six scored quizzes, saved to your progress.", "kind": "quizzes"},
]
LESSON_MODULES = ["alphabet", "numbers", "vocabulary", "phrases", "grammar"]

LETTERS = [chr(c) for c in range(ord("A"), ord("Z") + 1)]
NUMBERS = [str(n) for n in range(1, 11)]
# 0 is listed so learners see it was considered; ISLAN has no photo for it.
UNAVAILABLE_NUMBERS = [{"label": "0", "reason": "The ISLAN dataset has no photo for 0, and no other verified source is bundled."}]

# Vocabulary: (dataset label, display word). The label must match the INCLUDE / ISL60 class name.
VOCABULARY: List[Dict] = [
    {"key": "greetings", "title": "Greetings", "words": [
        ("Hello", "Hello"), ("How are you", "How are you?"), ("Good Morning", "Good morning"), ("Good afternoon", "Good afternoon"),
        ("Good evening", "Good evening"), ("Good night", "Good night"), ("Thank you", "Thank you"), ("Pleased", "Pleased"), ("Alright", "Alright")],
     "unavailable": []},
    {"key": "family", "title": "Family", "words": [
        ("Mother", "Mother"), ("Father", "Father"), ("Parent", "Parent"), ("Son", "Son"), ("Daughter", "Daughter"), ("Brother", "Brother"),
        ("Sister", "Sister"), ("Grandfather", "Grandfather"), ("Grandmother", "Grandmother"), ("Husband", "Husband"), ("Wife", "Wife"),
        ("Baby", "Baby"), ("Child", "Child"), ("Family", "Family"), ("Uncle", "Uncle")],
     "unavailable": []},
    {"key": "food", "title": "Food and Drinks", "words": [
        ("Tea", "Tea"), ("Drink", "Drink"), ("Cook", "Cook"), ("Pour", "Pour"), ("Vegetables", "Vegetables"), ("Onion", "Onion"),
        ("Lemon", "Lemon"), ("Carrot", "Carrot"), ("Cabbage", "Cabbage"), ("Cucumber", "Cucumber"), ("Chilli", "Chilli"), ("Knife", "Knife")],
     "unavailable": [
        {"label": "Water", "reason": "No single-word recording is bundled.", "phrase_video": "i_need_water"},
        {"label": "Food", "reason": "No single-word recording is bundled.", "phrase_video": "food_tasty"},
        {"label": "Milk", "reason": "No recording is bundled."}]},
    {"key": "education", "title": "Education", "words": [
        ("Teacher", "Teacher"), ("Student", "Student"), ("School", "School"), ("University", "University"), ("Library", "Library"),
        ("Book", "Book"), ("Pen", "Pen"), ("Pencil", "Pencil"), ("Paper", "Paper"), ("Exam", "Exam"), ("Maths", "Maths"), ("Science", "Science")],
     "unavailable": []},
    {"key": "healthcare", "title": "Healthcare", "words": [
        ("Doctor", "Doctor"), ("Patient", "Patient"), ("Hospital", "Hospital"), ("Medicine", "Medicine"), ("sick", "Sick"),
        ("healthy", "Healthy"), ("Fever", "Fever")],
     "unavailable": [{"label": "Pain", "reason": "No recording is bundled."}]},
    {"key": "emergency", "title": "Emergency", "words": [
        ("Police", "Police"), ("Injury", "Injury"), ("Cell phone", "Cell phone"), ("Telephone", "Telephone")],
     "unavailable": [
        {"label": "Help", "reason": "No single-word recording is bundled.", "phrase_video": "help_me"},
        {"label": "Fire", "reason": "No recording is bundled."},
        {"label": "Ambulance", "reason": "No recording is bundled. In an emergency in India, call 112."}]},
    {"key": "travel", "title": "Travel", "words": [
        ("Train", "Train"), ("Bus", "Bus"), ("Car", "Car"), ("Plane", "Plane"), ("Bicycle", "Bicycle"), ("Boat", "Boat"),
        ("Train Station", "Train station"), ("train ticket", "Train ticket"), ("Street or Road", "Street / road"), ("City", "City"),
        ("Location", "Location"), ("India", "India")],
     "unavailable": [{"label": "Bus stop", "reason": "No recording is bundled."}]},
    {"key": "shopping", "title": "Shopping", "words": [
        ("Market", "Market"), ("Store or Shop", "Store / shop"), ("Money", "Money"), ("Price", "Price"), ("Bill", "Bill"),
        ("expensive", "Expensive"), ("cheap", "Cheap"), ("Bank", "Bank"), ("Bag", "Bag"), ("Shirt", "Shirt"), ("Shoes", "Shoes")],
     "unavailable": []},
    {"key": "daily", "title": "Daily Activities", "words": [
        ("Come", "Come"), ("Give", "Give"), ("Hug", "Hug"), ("Busy", "Busy"), ("Jump", "Jump"), ("Close", "Close"), ("Exercise", "Exercise"),
        ("Today", "Today"), ("Tomorrow", "Tomorrow"), ("Yesterday", "Yesterday"), ("Morning", "Morning"), ("Night", "Night"), ("Time", "Time"),
        ("Bathroom", "Bathroom")],
     "unavailable": [{"label": "Sleep", "reason": "No recording is bundled."}]},
]

# Phrases: Scenario Assist video ids (isl_video_catalog.json) grouped for learning. Glosses are the dataset authors' labels
# (ISL-CSLTR "ISL Corpus sign glosses.csv"; ISLVT spreadsheet), copied exactly apart from spacing.
PHRASES: List[Dict] = [
    {"key": "greetings", "title": "Greetings & introductions", "items": [
        ("hi_how_are_you", "HI HOW YOU"), ("nice_to_meet_you", "NICE MEET YOU"), ("my_name_is", "MY NAME XXXXXXXX"),
        ("phone_number", "WHAT YOUR PHONE NUMBER")],
     "unavailable": []},
    {"key": "courtesy", "title": "Courtesy", "items": [
        ("thank_you_so_much", "THANK YOU SO MUCH"), ("you_are_welcome", "YOU WELCOME"), ("how_can_i_help", "HOW I HELP YOU")],
     "unavailable": []},
    {"key": "help_health", "title": "Help & health", "items": [
        ("help_me", "HELP ME"), ("i_need_water", "I NEED WATER"), ("fever", "I SUFFERING FROM FEVER"), ("got_hurt", "I GOT HURT"),
        ("feeling_cold", "I FEELING COLD"), ("tired", "I TIRED"), ("hungry", "I HUNGRY"),
        ("medicine_take_this", "YOU NEED A MEDICINE, TAKE THIS ONE"), ("grandfather_sick", "GRANDFATHER SICK")],
     "unavailable": [
        {"label": "Where is the hospital?", "reason": "No recording is bundled."},
        {"label": "I need a doctor.", "reason": "No recording is bundled."},
        {"label": "I am not feeling well.", "reason": "No recording is bundled."},
        {"label": "Please call an ambulance.", "reason": "No recording is bundled. In an emergency in India, call 112."},
        {"label": "I need medicine.", "reason": "No recording of this sentence is bundled.", "related_video": "medicine_take_this"}]},
    {"key": "conversation", "title": "Conversation", "items": [
        ("repeat_please", "YOU REPEAT PLEASE"), ("talk_slower", "YOU PLEASE TALK SLOWER"), ("not_sure", "I NOT REALLY SURE")],
     "unavailable": [{"label": "I don't understand.", "reason": "No recording is bundled."}]},
    {"key": "safety", "title": "Safety", "items": [
        ("do_not_hurt_me", "DONOT HURT ME"), ("stopped_by_someone", "I STOPPED BY SOMEONE")],
     "unavailable": []},
    {"key": "travel_daily", "title": "Travel & daily life", "items": [
        ("train_leave", "WHEN TRAIN LEAVE"), ("ticket_cost", "TICKETS COST WHAT"), ("bathroom", "I BATHROOM GO"),
        ("bring_water", "BRING WATER ME"), ("pour_water", "POUR SOME MORE WATER INTO THE GLASS"), ("food_tasty", "FOOD TASTE GOOD")],
     "unavailable": [
        {"label": "Where is the bus stop?", "reason": "No recording is bundled."},
        {"label": "How much does this cost?", "reason": "No recording of this sentence is bundled.", "related_video": "ticket_cost"}]},
]

# Grammar lessons. Each point is either "sourced" (cited statement) or "observed" (what dataset glosses show; not a rule).
GRAMMAR: List[Dict] = [
    {"slug": "isl-is-a-language", "title": "ISL is a language of its own", "points": [
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "Indian Sign Language (part of Indo-Pakistani Sign Language) is a natural sign language with its own grammar. It is not Hindi or English expressed with the hands."},
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "ISL has regional varieties, so a sign you learn in one city can differ from the sign used in another."},
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "Most signers fingerspell with a two-handed manual alphabet; some groups use systems based on Devanagari."},
        {"kind": "sourced", "source": "islrtc", "text": "ISLRTC (set up in 2015 under the Department of Empowerment of Persons with Disabilities) promotes ISL and trains teachers and interpreters; its dictionary is the reference for individual signs."},
    ], "examples": []},
    {"slug": "word-order", "title": "Basic sentence structure and word order", "points": [
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "ISL is predicate-final: the verb or describing word usually comes at the end of the sentence."},
        {"kind": "observed", "source": "islvt", "text": "In the ISLVT glosses, words such as 'is', 'are' and 'the' have no separate sign: 'Grandfather is sick' is glossed GRANDFATHER SICK."},
    ], "examples": [
        {"english": "Mother cooks food.", "gloss": "MOTHER FOOD COOK", "source": "islvt"},
        {"english": "I go to the bathroom.", "gloss": "I BATHROOM GO", "source": "islvt", "video": "bathroom"},
        {"english": "Children like to drink milk.", "gloss": "CHILDREN MILK DRINK LIKE", "source": "islvt"},
        {"english": "Grandfather is sick.", "gloss": "GRANDFATHER SICK", "source": "islvt", "video": "grandfather_sick"},
    ]},
    {"slug": "questions", "title": "Asking questions", "points": [
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "Question words such as WHERE, WHO and WHAT usually come at the end of the sentence (for example BANK WHERE for 'Where is the bank?')."},
        {"kind": "observed", "source": "isl_csltr", "text": "The ISL-CSLTR authors wrote some glosses with the question word first (WHERE YOU FROM, WHAT YOUR PHONE NUMBER). Written glosses are the authors' labels; watch the video rather than relying on the gloss order."},
    ], "examples": [
        {"english": "Hello, how are you?", "gloss": "HELLO YOU HOW?", "source": "islvt"},
        {"english": "What is the cost of tickets?", "gloss": "TICKETS COST WHAT", "source": "islvt", "video": "ticket_cost"},
        {"english": "What is your phone number?", "gloss": "WHAT YOUR PHONE NUMBER", "source": "isl_csltr", "video": "phone_number"},
    ]},
    {"slug": "negation", "title": "Negation (saying 'not')", "points": [
        {"kind": "observed", "source": "islvt", "text": "Our cited sources give no rule for negation. In the ISLVT glosses (one professional signer), NOT comes at the end of the sentence."},
        {"kind": "observed", "source": "isl_csltr", "text": "In the ISL-CSLTR glosses, NOT / DONOT is written before the verb. Treat both as examples, not as an official rule."},
    ], "examples": [
        {"english": "This is not my work.", "gloss": "THIS WORK MY NOT", "source": "islvt"},
        {"english": "She has no money.", "gloss": "SHE MONEY NOT", "source": "islvt"},
        {"english": "Pizza is not healthy food.", "gloss": "PIZZA FOOD HEALTHY NOT", "source": "islvt"},
        {"english": "I am not really sure.", "gloss": "I NOT REALLY SURE", "source": "isl_csltr", "video": "not_sure"},
    ]},
    {"slug": "time", "title": "Talking about time", "points": [
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "ISL verbs do not change form for past or future. Time is shown with separate signs (for example BEFORE, THEN, AFTER) or time words."},
    ], "examples": [
        {"english": "Grandmother had gone to the market.", "gloss": "BEFORE GRANDMOTHER MARKET GO FINISH", "source": "islvt"},
        {"english": "Grandmother will go to the market.", "gloss": "GRANDMOTHER MARKET GO WILL", "source": "islvt"},
        {"english": "Raju came before Tanu.", "gloss": "RAJU FIRST COME TANU AFTER", "source": "islvt"},
        {"english": "We are going out at night.", "gloss": "WE NIGHT GO OUT", "source": "islvt"},
    ]},
    {"slug": "non-manual-markers", "title": "Facial expressions and non-manual markers", "points": [
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "Non-manual features are part of ISL grammar: mouth patterns, mouth gestures, facial expression, body posture, head position and eye gaze."},
        {"kind": "note", "source": None, "text": "Our sources do not describe which expression marks which grammar point, so SANKETIKA does not teach specific expressions. Watch the signers' faces in the phrase videos."},
    ], "examples": [
        {"english": "Do not hurt me. (Watch the signer's face as well as the hands.)", "gloss": "DONOT HURT ME", "source": "isl_csltr", "video": "do_not_hurt_me"},
    ]},
    {"slug": "space", "title": "Using space and pointing", "points": [
        {"kind": "sourced", "source": "wikipedia_ipsl", "text": "Space is central to ISL grammar: people and places can be placed in the signing space and referred to again, and some verbs move between those locations to show who does what to whom."},
    ], "examples": []},
    {"slug": "sentence-practice", "title": "Simple sentence practice", "points": [
        {"kind": "observed", "source": "islvt", "text": "Put the signs in the order the ISLVT signer used. This is a self-check exercise; it is not scored or saved."},
    ], "examples": [
        {"english": "Mother cooks food.", "gloss": "MOTHER FOOD COOK", "source": "islvt", "exercise": True},
        {"english": "Children like to drink milk.", "gloss": "CHILDREN MILK DRINK LIKE", "source": "islvt", "exercise": True},
        {"english": "This is not my work.", "gloss": "THIS WORK MY NOT", "source": "islvt", "exercise": True},
        {"english": "What is the cost of tickets?", "gloss": "TICKETS COST WHAT", "source": "islvt", "exercise": True},
        {"english": "I go to the bathroom.", "gloss": "I BATHROOM GO", "source": "islvt", "exercise": True},
    ]},
]

# Grammar quiz questions: only statements from GRAMMAR above (sourced points, or what the cited glosses show).
GRAMMAR_QUESTIONS: List[Dict] = [
    {"ref": "word-order", "question": "According to the cited source, where does the verb usually go in an ISL sentence?",
     "options": ["At the end", "At the start", "Second, like English", "Anywhere; order never matters"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "questions", "question": "Where do question words such as WHERE or WHO usually go in ISL?",
     "options": ["At the end of the sentence", "Always first", "They are never signed", "After the subject only"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "time", "question": "How does ISL show past or future?",
     "options": ["With separate time signs such as BEFORE or AFTER", "By changing the verb's ending", "Only by fingerspelling", "It cannot"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "isl-is-a-language", "question": "What is ISL's relationship to spoken Hindi?",
     "options": ["A separate language with its own grammar", "Hindi signed word for word", "A dialect of ASL", "Hindi written in the air"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "isl-is-a-language", "question": "Most ISL signers fingerspell with which kind of manual alphabet?",
     "options": ["Two-handed", "One-handed, like ASL", "Devanagari only", "None; ISL has no fingerspelling"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "non-manual-markers", "question": "Which of these is a non-manual feature of ISL grammar?",
     "options": ["Eye gaze", "Voice pitch", "Handwriting", "Lip reading by the viewer"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "word-order", "question": "In the ISLVT dataset, how is 'Mother cooks food' glossed?",
     "options": ["MOTHER FOOD COOK", "MOTHER COOK FOOD", "COOK MOTHER FOOD", "FOOD COOK MOTHER"], "answer": 0, "source": "islvt"},
    {"ref": "negation", "question": "In the ISLVT glosses, where does NOT appear in 'She has no money'?",
     "options": ["At the end: SHE MONEY NOT", "At the start: NOT SHE MONEY", "It is left out", "Before SHE"], "answer": 0, "source": "islvt"},
    {"ref": "space", "question": "According to the cited source, what role does the signing space play in ISL?",
     "options": ["It places people and places and links them to verbs", "None; only handshape matters", "It shows the signer's mood only", "It replaces fingerspelling"], "answer": 0, "source": "wikipedia_ipsl"},
    {"ref": "isl-is-a-language", "question": "Why might a sign you learned differ from another signer's?",
     "options": ["ISL has regional varieties", "One of you is always wrong", "ISL changes every year", "Signs are random"], "answer": 0, "source": "wikipedia_ipsl"},
]

QUIZZES: List[Dict] = [
    {"key": "alphabet", "title": "Alphabet Quiz", "summary": "Identify letters from photos of real signers.", "plan": {"alphabet": 10}},
    {"key": "numbers", "title": "Numbers Quiz", "summary": "Identify numbers 1–10 from photos.", "plan": {"numbers": 8}},
    {"key": "vocabulary", "title": "Vocabulary Quiz", "summary": "Identify words from the signers' real hand movement.", "plan": {"vocabulary": 10}},
    {"key": "phrases", "title": "Common Phrases Quiz", "summary": "Identify the sentence signed in each video.", "plan": {"phrases": 8}},
    {"key": "grammar", "title": "Grammar Quiz", "summary": "Questions on the sourced grammar lessons.", "plan": {"grammar": 8}},
    {"key": "mixed", "title": "Mixed Assessment", "summary": "A mix of every module.", "plan": {"alphabet": 3, "numbers": 2, "vocabulary": 3, "phrases": 2, "grammar": 2}},
]
