"""Measure the live "segment" decision (config.SEQUENCE_MODEL_DECISION) through the REAL live service, at webcam-like frame rates.

    python -I scripts/eval_segment_live.py --out result.json

Each INCLUDE clip (32 frames over ~2.5 s, i.e. ~13 frames/s) is streamed taking every `step`-th frame (step 2 ~ 6.5/s = the browser's send rate,
step 3 ~ 4.3/s = a slow backend), followed by 2 "no hand" frames (= the signer lowers the hands; the browser sends exactly 2).
Still hands: every ISLAN photo held for 30 frames with landmark jitter (sigma 0.002), then lowered. Any word there is a false word.
The service runs with confidence threshold 0 so every decision and its confidence is recorded; the table then applies each threshold.
Threshold is chosen on VAL, reported on TEST. INCLUDE split is NOT signer-independent. Nothing is modified.
"""
import argparse, json, os, sys, time
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
THRESHOLDS = (0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--landmarks", default=r"E:\sanketika\data\include_full\landmarks.npz"); ap.add_argument("--records", default=r"E:\sanketika\data\include_full\include_full_records.jsonl")
    ap.add_argument("--islan", default=r"E:\sanketika\data\islan\islan_landmarks.npz"); ap.add_argument("--steps", default="1,2,3"); ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=None, help="word model checkpoint to test (default: the deployed one)")
    ap.add_argument("--index", default=r"E:\sanketika\data\include_full\landmarks_index.json")
    ap.add_argument("--extra", default="", help="also stream val/test clips of this merged file (scripts/merge_isl60.py); reported as val_extra / test_extra")
    ap.add_argument("--end-frames", type=int, default=None, help="override SEQUENCE_SEGMENT_END_NO_HAND_FRAMES; that many no-hand frames are sent after each clip")
    a = ap.parse_args(argv)
    from app.core.config import settings
    settings.SEQUENCE_LIVE_CAPTURE_DIR = ""          # measurement: never write live captures
    settings.USE_PERSONAL_WORD_MODEL = False         # measure the given/base model, not a personal one
    settings.SEQUENCE_MODEL_DECISION = "segment"
    settings.SEQUENCE_SEGMENT_CONFIDENCE = 0.0
    if a.end_frames:
        settings.SEQUENCE_SEGMENT_END_NO_HAND_FRAMES = a.end_frames
    tail = [(None, None)] * settings.SEQUENCE_SEGMENT_END_NO_HAND_FRAMES
    from app.schemas.sign_recognition import PredictSequenceRequest
    from app.services.sequence_service import sequence_service
    from app.services.sign_service import sign_service
    from scripts.eval_live_sequence import frames_of
    from scripts.train_include_landmarks import clean_label, load_records
    if a.model:
        assert sign_service.pytorch_classifier.reload(a.model), a.model
    assert sign_service.pytorch_classifier.is_ready()
    print("model", sign_service.pytorch_classifier.loaded_path, "features", sign_service.pytorch_classifier.feature_version, flush=True)
    idx = json.load(open(a.index, encoding="utf-8"))["clips"]
    t0 = time.time()

    def stream(sid, frames, aspect=4 / 3):
        words = []
        for k, (l, r) in enumerate(list(frames) + tail):
            res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=l, right_hand=r, reset=(k == 0), engine="model", aspect=aspect))
            if res.status == "recognized" and res.new_token_emitted and res.sign:
                words.append((res.sign, float(res.confidence or 0)))
        return words

    d = np.load(a.landmarks); recs = load_records(a.records)
    LM, PR, VL = d["landmarks"], d["present"], d["valid_len"]
    clips = []
    for i, cid in enumerate(str(x) for x in d["clip_id"]):
        r = recs.get(cid.split("::", 1)[1])
        if r and r["status"] == "clean" and r["official_split"] in ("val", "test"):
            clips.append((i, clean_label(r["label"]), r["official_split"]))
    entries = [(LM[i], PR[i], int(VL[i]), label, split, (idx[i].get("width") or 1920) / float(idx[i].get("height") or 1080)) for i, label, split in clips]
    if a.extra:
        z = np.load(a.extra); XL, XP, XV, Xy, Xs, XA = z["landmarks"], z["present"], z["valid_len"], z["label"], z["split"], z["aspect"]
        entries += [(XL[i], XP[i], int(XV[i]), str(Xy[i]), str(Xs[i]) + "_extra", float(XA[i])) for i in range(len(Xy)) if str(Xs[i]) in ("val", "test")]
    steps = [int(s) for s in a.steps.split(",")]
    rows = {s: [] for s in steps}
    for s in steps:
        for n, (lm, pr, vl, label, split, asp) in enumerate(entries):
            fr = list(frames_of(lm, pr, vl))[::s]
            rows[s].append({"label": label, "split": split, "words": stream(f"seg-{s}-{n}", fr, asp)})
    rng = np.random.default_rng(0); I0 = np.load(a.islan); I = {"landmarks": I0["landmarks"], "present": I0["present"]}; still = []
    for j in range(I["landmarks"].shape[0]):
        if not I["present"][j].any():
            continue
        def gen():
            for _ in range(30):
                hands = []
                for sl in (0, 1):
                    if I["present"][j][sl]:
                        p = I["landmarks"][j][sl] + rng.normal(0, 0.002, (21, 3))
                        hands.append([{"x": float(q[0]), "y": float(q[1]), "z": float(q[2])} for q in p])
                    else:
                        hands.append(None)
                yield hands[0], hands[1]
        still.append(stream(f"still-{j}", gen()))

    def table(rs):
        out = {}
        for t in THRESHOLDS:
            n = len(rs); first = [next(((w, c) for w, c in x["words"] if c >= t), None) for x in rs]
            ok = sum(f is not None and f[0] == x["label"] for f, x in zip(first, rs)); none = sum(f is None for f in first)
            out[str(t)] = {"n": n, "correct_%": round(100 * ok / n, 1), "wrong_%": round(100 * (n - ok - none) / n, 1), "no_word_%": round(100 * none / n, 1),
                           "precision_%": round(100 * ok / max(n - none, 1), 1)}
        return out

    res = {"steps": {}, "still_hand_false_word_%": {}}
    for s in steps:
        res["steps"][str(s)] = {sp: table([x for x in rows[s] if x["split"] == sp]) for sp in ("val", "test", "val_extra", "test_extra") if any(x["split"] == sp for x in rows[s])}
        res["steps"][str(s)]["test_mean_decisions_per_clip"] = round(float(np.mean([len(x["words"]) for x in rows[s] if x["split"] == "test"])), 2)
    for t in THRESHOLDS:
        res["still_hand_false_word_%"][str(t)] = round(100 * sum(any(c >= t for _, c in w) for w in still) / max(len(still), 1), 1)
    res.update({"still_hand_samples": len(still), "settings": {"end_no_hand_frames": settings.SEQUENCE_SEGMENT_END_NO_HAND_FRAMES, "min_frames": settings.SEQUENCE_SEGMENT_MIN_FRAMES,
                "max_frames": settings.SEQUENCE_SEGMENT_MAX_FRAMES, "min_motion": settings.SEQUENCE_MODEL_MIN_MOTION}, "elapsed_s": round(time.time() - t0),
                "note": "step 1 ~13 frames/s, 2 ~6.5/s (browser), 3 ~4.3/s. Threshold chosen on val. INCLUDE split not signer-independent."})
    json.dump(res, open(a.out, "w", encoding="utf-8"), indent=1)
    for s in steps:
        for sp in res["steps"][str(s)]:
            if not isinstance(res["steps"][str(s)][sp], dict):
                continue
            print(f"step {s} {sp}: " + " | ".join(f"t{t}: ok {v['correct_%']} wrong {v['wrong_%']} none {v['no_word_%']}" for t, v in res["steps"][str(s)][sp].items()))
    print("still-hand false words %:", res["still_hand_false_word_%"])
    print("RESULT saved", a.out, "elapsed", res["elapsed_s"], "s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
