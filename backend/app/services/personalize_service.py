"""Teach mode: learn the user's own way of signing (local, single device).

Flow: the live word mode saves each finished sign as a personal sample of the chosen word (hand landmarks only, no video) -> "Train" fine-tunes the BASE
word model on those samples mixed with INCLUDE training clips (replay, so the other words are not forgotten) -> the result is checked honestly:
  * per word with >= 3 samples, the NEWEST sample is held out and never trained on; its prediction before/after is reported;
  * INCLUDE validation accuracy before/after shows whether other words were damaged.
The personal model is saved next to the base model and loaded at start-up only if it was trained from the same base file (SHA-256 match).
"""
import hashlib
import json
import re
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from app.core.config import settings
from app.core.logging import logger
from app.ml.motion_features import augment_clip, clip_features_v2
from app.services.sign_service import SklearnSignClassifier, sign_service

BACKEND = Path(__file__).resolve().parents[2]


def _path(rel: str) -> Path:
    q = Path(rel)
    return q if q.is_absolute() else (BACKEND / q).resolve()


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _safe_dir(word: str) -> str:
    return re.sub(r"[^A-Za-z0-9 _().\-]", "_", word).strip()[:64] or "_"


class PersonalizeService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.job: Dict[str, Any] = {"state": "idle"}
        self._replay_cache: Optional[Tuple[list, list, np.ndarray, np.ndarray, np.ndarray]] = None

    # ------------------------------------------------------------------ paths / model files
    def base_model_path(self) -> Optional[Path]:
        r = SklearnSignClassifier._resolve_model_path(settings.PYTORCH_SEQUENCE_MODEL_PATH)
        return Path(r) if r else None

    def personal_model_path(self) -> Path:
        return _path(settings.WORD_MODEL_PERSONAL_PATH)

    def teach_dir(self) -> Path:
        return _path(settings.TEACH_DATA_DIR)

    def _personal_meta(self) -> Optional[Dict[str, Any]]:
        p = self.personal_model_path()
        m = p.with_name(p.stem + "_info.json")
        if not p.exists() or not m.exists():
            return None
        try:
            return json.loads(m.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return None

    def apply_personal_on_startup(self) -> None:
        """Use the personal model if enabled, present, and trained from the current base model file."""
        if not settings.USE_PERSONAL_WORD_MODEL:
            return
        meta, base = self._personal_meta(), self.base_model_path()
        if not meta or not base:
            return
        if meta.get("base_sha256") != _sha256(base):
            logger.warning("Personal word model ignored: it was trained from a different base model.")
            return
        if sign_service.pytorch_classifier.reload(str(self.personal_model_path())):
            logger.info(f"Using personal word model ({meta.get('samples_used')} samples, {len(meta.get('words', []))} words).")

    # ------------------------------------------------------------------ samples
    def save_sample(self, word: str, lm: np.ndarray, present: np.ndarray, aspect: float) -> int:
        d = self.teach_dir() / _safe_dir(word)
        d.mkdir(parents=True, exist_ok=True)
        ts = time.strftime("%Y%m%dT%H%M%S") + f"_{int(time.time() * 1000) % 1000:03d}"
        np.savez_compressed(d / f"{ts}.npz", landmarks=lm.astype(np.float32), present=present.astype(np.uint8), aspect=np.float32(aspect), word=np.asarray(word))
        return len(list(d.glob("*.npz")))

    def _samples(self) -> Dict[str, List[Path]]:
        out: Dict[str, List[Path]] = {}
        root = self.teach_dir()
        if not root.exists():
            return out
        for f in sorted(root.glob("*/*.npz")):
            try:
                w = str(np.load(f)["word"])
            except Exception:  # noqa: BLE001
                continue
            out.setdefault(w, []).append(f)
        return out

    def delete_word(self, word: str) -> int:
        files = self._samples().get(word, [])
        for f in files:
            f.unlink(missing_ok=True)
        return len(files)

    def summary(self) -> Dict[str, Any]:
        clf = sign_service.pytorch_classifier
        samples = {w: len(fs) for w, fs in self._samples().items()}
        meta = self._personal_meta()
        using = bool(clf.loaded_path) and Path(clf.loaded_path).resolve() == self.personal_model_path()
        return {"samples": samples, "min_samples_per_word": settings.TEACH_MIN_SAMPLES_PER_WORD, "personal_model": meta, "using_personal_model": using,
                "job": dict(self.job), "vocabulary_size": len([c for c in clf.classes if c != "Still"]), "vocabulary": [str(c) for c in clf.classes if c != "Still"]}

    def reset_model(self) -> Dict[str, Any]:
        """Go back to the base word model (personal samples are kept)."""
        base = self.base_model_path()
        if base:
            sign_service.pytorch_classifier.reload(str(base))
        p = self.personal_model_path()
        for f in (p, p.with_name(p.stem + "_info.json")):
            f.unlink(missing_ok=True)
        return self.summary()

    # ------------------------------------------------------------------ training
    def start_training(self) -> Dict[str, Any]:
        with self._lock:
            if self.job.get("state") == "running":
                return self.summary()
            ok_words = [w for w, fs in self._samples().items() if len(fs) >= settings.TEACH_MIN_SAMPLES_PER_WORD and w in sign_service.pytorch_classifier.classes]
            if not ok_words:
                self.job = {"state": "error", "message": f"Record at least {settings.TEACH_MIN_SAMPLES_PER_WORD} samples of a word first."}
                return self.summary()
            self.job = {"state": "running", "message": "Preparing...", "progress": 0.0, "started": time.time()}
            threading.Thread(target=self._train_safe, daemon=True).start()
        return self.summary()

    def _train_safe(self) -> None:
        try:
            self._train()
        except Exception as e:  # noqa: BLE001
            logger.exception("Teach-mode training failed")
            self.job = {"state": "error", "message": f"Training failed: {type(e).__name__}: {e}"}

    def _replay(self):
        if self._replay_cache is None:
            from app.ml.motion_features import resample_index  # noqa: F401  (same package; keeps import local)
            lmp, idxp, recp = _path(settings.TEACH_REPLAY_LANDMARKS), _path(settings.TEACH_REPLAY_INDEX), _path(settings.TEACH_REPLAY_RECORDS)
            if not (lmp.exists() and idxp.exists() and recp.exists()):
                self._replay_cache = ([], [], np.zeros(0), np.zeros(0, int), np.zeros(0, dtype="<U5"))
                return self._replay_cache
            d = np.load(lmp); idx = json.loads(idxp.read_text(encoding="utf-8"))["clips"]
            recs = {}
            for line in recp.read_text(encoding="utf-8").splitlines():
                r = json.loads(line); recs[r["original_path"]] = r
            cls = {c: i for i, c in enumerate(sign_service.pytorch_classifier.classes)}
            LM, PR, VL = d["landmarks"], d["present"], d["valid_len"]      # read each array once (npz members are re-read on every access)
            L, P, A, Y, S = [], [], [], [], []
            for i, cid in enumerate(str(x) for x in d["clip_id"]):
                r = recs.get(cid.split("::", 1)[1])
                if not r or r["status"] != "clean" or r["official_split"] not in ("train", "val"):
                    continue
                w = re.sub(r"^\s*\d+\.\s*", "", r["label"]).strip()
                vl = int(VL[i])
                if w not in cls or vl < 2:
                    continue
                L.append(LM[i][:vl].astype(np.float32)); P.append(PR[i][:vl].astype(np.float32))
                A.append((idx[i].get("width") or 1920) / float(idx[i].get("height") or 1080)); Y.append(cls[w]); S.append(r["official_split"])
            self._replay_cache = (L, P, np.array(A), np.array(Y), np.array(S))
        return self._replay_cache

    def _train(self) -> None:
        import torch
        import torch.nn as nn
        from app.ml.temporal_model import ISLTemporalGRU
        base = self.base_model_path()
        if not base:
            raise RuntimeError("base word model not found")
        ck = torch.load(base, map_location="cpu", weights_only=False)
        classes = list(ck["classes"]); dim = int(ck.get("input_dim", 254)); fv = str(ck.get("features", "v1_shape"))
        cidx = {c: i for i, c in enumerate(classes)}

        def feats(lm, pr, asp):
            return clip_features_v2(lm, pr, asp)[:, :dim]

        def new_net():
            n = ISLTemporalGRU(num_classes=len(classes), input_dim=dim, hidden_dim=int(ck.get("hidden_dim", 128)), num_layers=int(ck.get("num_layers", 2)))
            n.load_state_dict(ck["model_state_dict"]); return n

        self.job.update(message="Loading your samples and INCLUDE replay data...", progress=0.05)
        train_s, held = [], []
        for w, files in self._samples().items():
            if w not in cidx or len(files) < settings.TEACH_MIN_SAMPLES_PER_WORD:
                continue
            arr = []
            for f in files:
                z = np.load(f); arr.append((z["landmarks"].astype(np.float32), z["present"].astype(np.float32), float(z["aspect"]), cidx[w]))
            held.append(arr[-1]); train_s.extend(arr[:-1])            # newest sample of each word is never trained on
        L, P, A, Y, S = self._replay()
        rep_tr = np.nonzero(S == "train")[0]; rep_va = np.nonzero(S == "val")[0]
        rng = np.random.default_rng(0); torch.manual_seed(0)
        net = new_net(); net.eval()

        def predict(n, items):
            if not items:
                return np.zeros((0, len(classes)))
            with torch.no_grad():
                return torch.softmax(n(torch.from_numpy(np.stack([feats(lm, pr, a) for lm, pr, a, _ in items]))), 1).numpy()

        def val_acc(n):
            if len(rep_va) == 0:
                return None
            with torch.no_grad():
                X = torch.from_numpy(np.stack([feats(L[i], P[i], A[i]) for i in rep_va]))
                return round(float((n(X).argmax(1).numpy() == Y[rep_va]).mean()), 4)

        before_held = predict(net, held); before_val = val_acc(net)
        net.train()
        opt = torch.optim.AdamW(net.parameters(), lr=3e-4, weight_decay=1e-3)
        lossf = nn.CrossEntropyLoss(label_smoothing=0.05)
        steps = max(1, int(settings.TEACH_TRAIN_STEPS))
        for step in range(steps):
            batch = []
            for _ in range(12):
                lm, pr, a, y = train_s[int(rng.integers(len(train_s)))]
                lm2, pr2, a2 = augment_clip(lm, pr, a, rng); batch.append((feats(lm2, pr2, a2), y))
            for _ in range(20 if len(rep_tr) else 0):
                i = rep_tr[int(rng.integers(len(rep_tr)))]
                lm2, pr2, a2 = augment_clip(L[i], P[i], A[i], rng); batch.append((feats(lm2, pr2, a2), int(Y[i])))
            bx = torch.from_numpy(np.stack([b[0] for b in batch])); by = torch.tensor([b[1] for b in batch]).long()
            opt.zero_grad(); loss = lossf(net(bx), by); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 2.0); opt.step()
            if step % 20 == 0:
                self.job.update(message=f"Training on your samples... {round(100 * step / steps)}%", progress=0.1 + 0.8 * step / steps)
        net.eval()
        after_held = predict(net, held); after_val = val_acc(net)

        def held_report(p):
            return [{"word": classes[y], "predicted": classes[int(q.argmax())], "confidence": round(float(q.max()), 2), "correct": bool(int(q.argmax()) == y)}
                    for q, (_, _, _, y) in zip(p, held)]
        words = sorted({classes[y] for *_, y in train_s})
        info = {"trained_at": time.strftime("%Y-%m-%d %H:%M:%S"), "words": words, "samples_used": len(train_s), "held_out": len(held),
                "held_out_before": held_report(before_held), "held_out_after": held_report(after_held),
                "held_out_correct_before": int(sum(int(q.argmax()) == y for q, (*_, y) in zip(before_held, held))),
                "held_out_correct_after": int(sum(int(q.argmax()) == y for q, (*_, y) in zip(after_held, held))),
                "include_val_accuracy_before": before_val, "include_val_accuracy_after": after_val,
                "base_model": str(base), "base_sha256": _sha256(base), "features": fv,
                "note": "Held-out = the newest sample of each word, never trained on. One person, few samples: a small check, not a benchmark."}
        p = self.personal_model_path()
        torch.save({"model_state_dict": net.state_dict(), "classes": classes, "input_dim": dim, "hidden_dim": int(ck.get("hidden_dim", 128)),
                    "num_layers": int(ck.get("num_layers", 2)), "arch": "gru", "features": fv, "personal": info}, p)
        p.with_name(p.stem + "_info.json").write_text(json.dumps(info, indent=1), encoding="utf-8")
        if settings.USE_PERSONAL_WORD_MODEL:
            sign_service.pytorch_classifier.reload(str(p))
        self.job = {"state": "done", "message": (f"Done. Your held-out samples: {info['held_out_correct_before']}/{len(held)} correct before, "
                                                 f"{info['held_out_correct_after']}/{len(held)} after."), "progress": 1.0}


personalize_service = PersonalizeService()
personalize_service.apply_personal_on_startup()
