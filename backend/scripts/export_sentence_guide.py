"""Build frontend/public/sentence-practice.html: animated hand skeletons of how the ISL-CSLTR signers performed each sentence the sentence model knows.

    python -I scripts/export_sentence_guide.py [--per-sentence 2]

Uses the word guide template (scripts/sign_guide_template.html). Per sentence the videos with the most frames showing a hand are chosen.
Only MediaPipe hand landmarks (x, y, 3 decimals, every 2nd frame) are stored; no video frames or faces.
"""
import argparse, json, os, sys
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
sys.path.insert(0, HERE)
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
from train_sentence_model_v2 import load, norm_sentence  # noqa: E402

TEMPLATE = Path(HERE) / "sign_guide_template.html"
TEXT = [
    ("<title>SANKETIKA – word practice guide</title>", "<title>SANKETIKA – sentence practice guide</title>"),
    ("<h1>Word practice guide — how the INCLUDE signers made each sign</h1>", "<h1>Sentence practice guide — how the ISL-CSLTR signers signed each sentence</h1>"),
    ("of a signer from the INCLUDE dataset, the exact version the word model learned.", "of a signer from the ISL-CSLTR dataset, the version the sentence model learned."),
    ('aria-label="Words"', 'aria-label="Sentences"'),
    (" · model confidence on this video ${Math.round(e.confidence * 100)}%`", "`"),
    ("sign lasts ${", "sentence lasts ${"),
    (".word { font-size:28px;", ".word { font-size:20px;"),
    ("<li>Open the app, choose <b>Words (262)</b>, press <b>Start Recognition</b>.</li>", "<li>Open the app, choose <b>Sentences</b>, press <b>Start Recognition</b>.</li>"),
    ("<li>Raise your hands, make the sign <b>once</b> at the speed shown (press Slow to learn it first).</li>",
     "<li>Raise your hands and sign the <b>whole sentence</b> without lowering them in between, at about the speed shown.</li>"),
    ("<li>Drop your hands <b>out of the camera picture</b> and wait about half a second. The word (or \"Not sure\" with 3 guesses) appears then.</li>",
     "<li>Drop your hands <b>out of the camera picture</b> for about a second. The sentence (or \"Not sure\" with 3 guesses) appears then.</li>"),
    ("look the word up in an ISL dictionary video (ISLRTC); your regional version may differ from the INCLUDE signers' version.",
     "see the ISL-CSLTR videos; your regional version may differ from these signers' version."),
]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=r"E:\sanketika\data\isl_csltr"); ap.add_argument("--per-sentence", type=int, default=2)
    ap.add_argument("--model", default=os.path.join(HERE, "..", "models", "isl_sentence_v2.pt"))
    ap.add_argument("--out", default=os.path.abspath(os.path.join(HERE, "..", "..", "frontend", "public", "sentence-practice.html")))
    a = ap.parse_args(argv)
    import torch
    from app.services.sentence_model_service import pretty
    ck = torch.load(a.model, map_location="cpu", weights_only=False)
    classes, display = ck["classes"], ck.get("display", {})
    L, P, A, y, _ = load(a.root)
    d = np.load(os.path.join(a.root, "isl_csltr_landmarks.npz")); fps = d["fps"]; fr = d["frames_reported"]; vl = d["valid_len"]
    out = []
    for c in classes:
        ids = [i for i, s in enumerate(y) if s == c]
        ids.sort(key=lambda i: -(float(P[i].any(1).mean()) * min(len(P[i]), 60)))
        ex = []
        for i in ids[: a.per_sentence]:
            lm, pr = L[i][::2], P[i][::2]
            frames = [[[round(float(v), 3) for p in lm[t, s] for v in p[:2]] if pr[t, s] else None for s in (0, 1)] for t in range(len(lm))]
            secs = float(fr[i] / fps[i]) * len(L[i]) / max(int(vl[i]), 1) if fps[i] else len(L[i]) / 25.0
            w, h = (1920, 1080) if A[i] > 1 else (240, 320)
            ex.append({"frames": frames, "seconds": round(secs, 2), "w": w, "h": h, "confidence": 1.0, "both_hands": round(float(pr.all(1).mean()), 2)})
        out.append({"word": pretty(display.get(c) or c), "examples": ex})
    html = TEMPLATE.read_text(encoding="utf-8")
    for x, z in TEXT:
        assert x in html, x[:50]
        html = html.replace(x, z)
    html = html.replace("/*__SIGN_DATA__*/[]", json.dumps(out, separators=(",", ":")))
    Path(a.out).write_text(html, encoding="utf-8")
    print("saved", a.out, len(out), "sentences", round(len(html) / 1024), "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
