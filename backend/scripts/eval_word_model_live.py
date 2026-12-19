"""Choose the live settings for a word model from measurements, through the REAL live pipeline (app.services.sequence_service, engine "model").

    python -I eval_word_model_live.py --model models/isl_include263_gru.pt --threshold 0.5 --both-ratio 0.0 --out result.json

A) Replay: every clean TEST clip of the given INCLUDE landmark set is streamed frame by frame (as the browser does). Per clip: first word emitted, correct or not.
B) False words: every ISLAN photo (hands held still, not a word sign) is streamed as 30 identical frames plus small landmark jitter (sigma 0.002, like webcam
   noise). Any word emitted is a false word.
Only process-local settings are changed (threshold, both-hands gate); no file is modified. Not signer-independent (INCLUDE has no signer IDs).
"""
import argparse, json, os, sys, time
from collections import Counter
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True); ap.add_argument("--threshold", type=float, required=True); ap.add_argument("--both-ratio", type=float, required=True)
    ap.add_argument("--landmarks", default=r"E:\sanketika\data\include_full\landmarks.npz"); ap.add_argument("--records", default=r"E:\sanketika\data\include_full\include_full_records.jsonl")
    ap.add_argument("--islan", default=r"E:\sanketika\data\islan\islan_landmarks.npz"); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.environ["PYTORCH_SEQUENCE_MODEL_PATH"] = a.model          # read by Settings at import
    from app.core.config import settings
    settings.PYTORCH_SEQUENCE_MODEL_PATH = a.model
    settings.SIGN_CONFIDENCE_THRESHOLD = a.threshold
    settings.SEQUENCE_MODEL_MIN_BOTH_RATIO = a.both_ratio
    from app.schemas.sign_recognition import PredictSequenceRequest
    from app.services.sequence_service import sequence_service
    from app.services.sign_service import sign_service
    from scripts.eval_live_sequence import frames_of
    from scripts.train_include_landmarks import clean_label, load_records
    assert sign_service.pytorch_classifier.is_ready() and len(sign_service.pytorch_classifier.classes) > 0
    vocab = len(sign_service.pytorch_classifier.classes)
    t0 = time.time()

    def stream(sid, frames):
        first = None
        for k, (l, r) in enumerate(frames):
            res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=l, right_hand=r, reset=(k == 0), engine="model"))
            if res.sign and res.status in ("recognized", "sentence_completed") and res.new_token_emitted and first is None:
                first = res.sign
        return first

    d = np.load(a.landmarks); recs = load_records(a.records); rows = []
    for i, cid in enumerate(str(x) for x in d["clip_id"]):
        r = recs.get(cid.split("::", 1)[1])
        if not r or r["status"] != "clean" or r["official_split"] != "test":
            continue
        first = stream(f"rp-{i}", frames_of(d["landmarks"][i], d["present"][i], d["valid_len"][i]))
        rows.append({"label": clean_label(r["label"]), "first": first, "both_hand_ratio": round(float(d["present"][i][: int(d["valid_len"][i])].all(1).mean()), 3)})
    n = len(rows); ok = sum(x["first"] == x["label"] for x in rows); none = sum(x["first"] is None for x in rows)
    one_handed = [x for x in rows if x["both_hand_ratio"] < 0.5]
    rng = np.random.default_rng(0); I = np.load(a.islan); fw = Counter(); nf = 0
    for j in range(I["landmarks"].shape[0]):
        if not I["present"][j].any():
            continue
        nf += 1
        def still():
            for _ in range(30):
                hands = []
                for s in (0, 1):
                    if I["present"][j][s]:
                        p = I["landmarks"][j][s] + rng.normal(0, 0.002, (21, 3))
                        hands.append([{"x": float(q[0]), "y": float(q[1]), "z": float(q[2])} for q in p])
                    else:
                        hands.append(None)
                yield hands[0], hands[1]
        w = stream(f"st-{j}", still())
        if w:
            fw[w] += 1
    out = {"model": a.model, "vocabulary": vocab, "threshold": a.threshold, "both_hands_gate": a.both_ratio, "min_window": settings.SEQUENCE_MODEL_MIN_WINDOW, "min_motion": settings.SEQUENCE_MODEL_MIN_MOTION,
           "replay_test_clips": n, "first_word_correct": round(ok / n, 4), "first_word_wrong": round((n - ok - none) / n, 4), "no_word": round(none / n, 4),
           "one_handed_clips": len(one_handed), "one_handed_correct": round(sum(x["first"] == x["label"] for x in one_handed) / max(len(one_handed), 1), 4),
           "still_hand_samples": nf, "still_hand_false_word_rate": round(sum(fw.values()) / max(nf, 1), 4), "still_hand_false_words_top": fw.most_common(5),
           "elapsed_s": round(time.time() - t0), "note": "Live-pipeline replay; INCLUDE split is not signer-independent; still hands = ISLAN photos with jitter."}
    json.dump({**out, "rows": rows}, open(a.out, "w", encoding="utf-8"), indent=1)
    print("RESULT", json.dumps(out), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
