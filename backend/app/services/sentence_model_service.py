"""Whole-sentence recogniser (closed set: the ISL-CSLTR sentences it was trained on; scripts/train_sentence_model_v2.py).

Used by the live "Sentences" mode: the user signs one whole sentence, lowers the hands, and the model picks the closest trained sentence.
It can only output one of its trained sentences; anything else is answered with "Not sure" below the confidence threshold.
"""
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

from app.core.config import settings
from app.core.logging import logger
from app.ml.motion_features import FEATURE_VERSION, clip_features_v2


FIXES = {"hi how are you": "Hi, how are you?", "he she is my friend": "He/she is my friend.", "my name is xxxxxxxx": "My name is ...",
         "i am fine thank you sir": "I am fine, thank you sir.", "which collegeschool are you from": "Which college/school are you from?",
         "had your food": "Had your food?", "i am age": "I am (age).", "turn on light turn off light": "Turn on the light / turn off the light.",
         "i like you i love you": "I like you / I love you.", "you do anything i do not care": "Whatever you do, I do not care.",
         "you need a medicine take this one": "You need medicine, take this one.", "could you please talk slower": "Could you please talk slower?",
         "what you want": "What do you want?"}


def pretty(sentence: str) -> str:
    s = " ".join(sentence.strip().split())
    if not s:
        return s
    key = " ".join("".join(ch for ch in s.lower() if ch.isalnum() or ch == " ").split())
    if key in FIXES:
        return FIXES[key]
    s = " ".join({"i": "I", "im": "I'm", "dont": "don't", "doesnt": "doesn't", "didnt": "didn't", "cant": "can't", "whats": "what's"}.get(w.lower(), w)
                 for w in s.split())
    s = s[0].upper() + s[1:]
    w = s.lower().split()
    q = w[0] in {"what", "where", "when", "who", "why", "how", "are", "is", "do", "does", "did", "can", "could", "will", "which", "shall"} and not (
        w[0] == "do" and len(w) > 1 and w[1] == "not")
    return s.rstrip(".?!") + ("?" if q else ".")


class SentenceModel:
    def __init__(self) -> None:
        self.net = None
        self.classes: List[str] = []
        self.display: dict = {}
        self.T = 48
        self.input_dim = 0
        self.loaded_path: Optional[str] = None
        self.load(settings.SENTENCE_MODEL_PATH)

    def load(self, path: str) -> bool:
        try:
            import torch
            from app.ml.temporal_model import ISLTemporalGRU
            p = Path(path)
            if not p.is_absolute():
                p = Path(__file__).resolve().parents[2] / p
            if not p.exists():
                logger.info(f"SentenceModel: no model at {p} (Sentences mode unavailable)")
                return False
            ck = torch.load(p, map_location="cpu", weights_only=False)
            if ck.get("features") != FEATURE_VERSION:
                logger.warning(f"SentenceModel: {p} has features {ck.get('features')}, expected {FEATURE_VERSION}; not loaded")
                return False
            net = ISLTemporalGRU(num_classes=len(ck["classes"]), input_dim=ck["input_dim"], hidden_dim=ck.get("hidden_dim", 128), num_layers=ck.get("num_layers", 2))
            net.load_state_dict(ck["model_state_dict"]); net.eval()
            self.net, self.classes, self.display = net, list(ck["classes"]), dict(ck.get("display") or {})
            self.T, self.input_dim, self.loaded_path = int(ck.get("T", 48)), int(ck["input_dim"]), str(p)
            logger.info(f"SentenceModel: loaded {len(self.classes)} sentences from {p}")
            return True
        except Exception as e:  # noqa: BLE001
            logger.warning(f"SentenceModel: load failed: {e}")
            self.net = None
            return False

    def is_ready(self) -> bool:
        return self.net is not None

    def text(self, cls: str) -> str:
        return pretty(self.display.get(cls) or cls)

    def sentences(self) -> List[str]:
        return [self.text(c) for c in self.classes]

    def predict_top_k(self, lm: np.ndarray, pr: np.ndarray, aspect: float, k: int = 3) -> List[Tuple[str, float]]:
        if self.net is None:
            return []
        import torch
        x = clip_features_v2(lm, pr, aspect, out_len=self.T)[:, : self.input_dim]
        with torch.no_grad():
            p = torch.softmax(self.net(torch.from_numpy(x[None].astype(np.float32))), 1)[0].numpy()
        top = np.argsort(-p)[:k]
        return [(self.text(self.classes[i]), float(p[i])) for i in top]


sentence_model = SentenceModel()
