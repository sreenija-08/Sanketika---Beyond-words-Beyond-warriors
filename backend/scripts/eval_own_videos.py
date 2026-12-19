"""Where does recognition fail for a NEW signer? Test the deployed word model on your own recorded videos, three ways, on the same videos:

  A  whole clip   - exactly what training/test did: 32 evenly spaced frames, resampled to 30, one decision per clip. Also tried mirrored.
  B  live @ ~13/s - the same 32 frames streamed frame by frame through the real live pipeline (sequence_service, engine "model").
                    This is how the earlier "31% live" number was measured on INCLUDE.
  C  live @ 6.7/s - frames taken every 150 ms (the browser's send rate in LiveHub.jsx) streamed through the live pipeline. Closest to the webcam.

    python -I scripts/eval_own_videos.py --videos "D:\\my_signs"            # your videos: Mother_1.mp4, How are you_2.mp4, sick 3.mov, or Mother/1.mp4
    python -I scripts/eval_own_videos.py --include-check                    # same three measurements on INCLUDE test clips of the same words (no videos needed)

Reading the result:  A high, C low -> the live pipeline is the main fault.  A low -> the training data does not match you (data / features).
Uses the deployed checkpoint and live settings (backend/.env + app/core/config.py). Nothing is modified; results go to models/eval/.
"""
import argparse, hashlib, importlib.util, json, os, re, sys, time
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
HAND_MODEL = os.path.abspath(os.path.join(HERE, "..", "models", "hand_landmarker.task"))
HAND_MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
EXTRACTOR = os.path.abspath(os.path.join(HERE, "..", "..", "cloud_datasets", "stage3a4", "stage3a4_extractor.py"))
VIDEO_EXT = (".mov", ".mp4", ".avi", ".mkv", ".m4v", ".webm", ".3gp")
WORDS = ["Mother", "School", "Doctor", "Medicine", "Telephone", "Cat", "How are you", "sick", "Kitchen", "Chair"]
BROWSER_STEP_S = 0.150


def norm(s):
    return re.sub(r"\s+", " ", re.sub(r"[_\-]+", " ", s)).strip().lower()


def label_for(path, root, classes):
    """Word from the file name ('How are you_2.mp4', 'sick 3.mov', 'Mother(1).mp4') or from the parent folder ('Mother/1.mp4')."""
    by = {norm(c): c for c in classes}
    stem = re.sub(r"[\s_\-]*(\(\d+\)|\d+)$", "", Path(path).stem)
    if norm(stem) in by:
        return by[norm(stem)]
    parent = Path(path).parent
    if parent != Path(root) and norm(parent.name) in by:
        return by[norm(parent.name)]
    return None


class Extractor:
    def __init__(self):
        if hashlib.sha256(open(HAND_MODEL, "rb").read()).hexdigest() != HAND_MODEL_SHA256:
            raise SystemExit("BLOCKED: hand_landmarker.task SHA-256 differs from the one used for training")
        spec = importlib.util.spec_from_file_location("s4x", EXTRACTOR)
        self.m = importlib.util.module_from_spec(spec); spec.loader.exec_module(self.m)
        import cv2, mediapipe as mp
        from mediapipe.tasks import python as mpt
        from mediapipe.tasks.python import vision
        self.cv2, self.mp = cv2, mp
        self.lm = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=mpt.BaseOptions(model_asset_path=HAND_MODEL), running_mode=vision.RunningMode.IMAGE,
                                                            num_hands=2, min_hand_detection_confidence=0.5, min_hand_presence_confidence=0.5, min_tracking_confidence=0.5))

    def duration(self, path):
        cap = self.cv2.VideoCapture(path); fps = float(cap.get(self.cv2.CAP_PROP_FPS) or 0); n = int(cap.get(self.cv2.CAP_PROP_FRAME_COUNT) or 0); cap.release()
        return (n / fps) if fps > 0 and n > 0 else None

    def run(self, path, n_frames):
        self.m.N_FRAMES = int(n_frames)                     # same per-clip code as the Kaggle extraction; only the number of evenly spaced frames changes
        rec, lm, pr, _sc, vl = self.m.process_video(self.cv2, np, self.mp, self.lm, path)
        return rec, lm, pr, int(vl)


def mirror(lm, pr):
    """Mirror a clip (as if the video were flipped left-right): x -> 1-x and the two hand slots swap."""
    m = lm[:, ::-1].copy(); m[..., 0] = np.where(m[..., 0] != 0, 1.0 - m[..., 0], 0.0)
    return m, pr[:, ::-1].copy()


def whole_clip(net, classes, lm, pr, vl, aspect=16 / 9):
    """Whole-sign prediction with the features the loaded checkpoint was trained on (v1 shape, or v2 shape + motion)."""
    import torch
    from app.ml.motion_features import FEATURE_VERSION, clip_features_v2
    from app.ml.temporal_model import compute_temporal_feature_sequence
    from app.services.sign_service import sign_service
    from app.utils.landmark_extractor import LandmarkExtractor
    from scripts.train_include_landmarks import resample, spatial_128
    clf = sign_service.pytorch_classifier
    if clf.feature_version == FEATURE_VERSION:
        x = clip_features_v2(np.asarray(lm[:vl], np.float32), np.asarray(pr[:vl], np.float32), aspect)[:, : clf.input_dim]
    else:
        x = compute_temporal_feature_sequence(resample(spatial_128(lm, pr, vl, LandmarkExtractor.normalize_two_hands)))
    with torch.no_grad():
        p = torch.softmax(net(torch.from_numpy(x[None].astype(np.float32))), 1)[0].numpy()
    top = np.argsort(-p)[:3]
    return [(classes[i], round(float(p[i]), 3)) for i in top]


def live(lm, pr, vl, sid, step=1):
    from app.schemas.sign_recognition import PredictSequenceRequest
    from app.services.sequence_service import sequence_service
    from scripts.eval_live_sequence import frames_of
    words = []
    for k, (l, r) in enumerate(list(frames_of(lm, pr, vl))[::step]):
        res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=l, right_hand=r, reset=(k == 0), engine="model"))
        if res.sign and res.status in ("recognized", "sentence_completed") and res.new_token_emitted:
            words.append((res.sign, round(float(res.confidence or 0), 3)))
    return words


def main(argv=None):
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--videos"); g.add_argument("--include-check", action="store_true")
    ap.add_argument("--words", default=",".join(WORDS), help="comma-separated; 'all' = every word (include-check only)")
    ap.add_argument("--landmarks", default=r"E:\sanketika\data\include_full\landmarks.npz"); ap.add_argument("--records", default=r"E:\sanketika\data\include_full\include_full_records.jsonl")
    a = ap.parse_args(argv)
    from app.core.config import settings
    from app.services.sign_service import sign_service
    clf = sign_service.pytorch_classifier
    if not clf.is_ready():
        print("BLOCKED: word model not loaded:", clf.load_warning); return 2
    net, classes = clf.model, clf.classes
    words = classes if a.words == "all" else [w.strip() for w in a.words.split(",")]
    missing = [w for w in words if w not in classes]
    if missing:
        print("BLOCKED: not in the model vocabulary:", missing); return 2
    t0 = time.time(); rows = []

    if a.include_check:
        from scripts.train_include_landmarks import clean_label, load_records
        d = np.load(a.landmarks); recs = load_records(a.records)
        LM, PR, VL = d["landmarks"], d["present"], d["valid_len"]
        for i, cid in enumerate(str(x) for x in d["clip_id"]):
            r = recs.get(cid.split("::", 1)[1])
            if not r or r["status"] != "clean" or r["official_split"] != "test" or clean_label(r["label"]) not in words:
                continue
            lm, pr, vl = LM[i], PR[i], int(VL[i])
            rows.append({"video": cid, "word": clean_label(r["label"]), "hand_frames": round(float(pr[:vl].any(1).mean()), 2) if vl else 0.0,
                         "A_top3": whole_clip(net, classes, lm, pr, vl), "A_mirrored_top3": whole_clip(net, classes, *mirror(lm, pr), vl),
                         "B_live_words": live(lm, pr, vl, f"inc-b-{i}"), "C_live_words": live(lm, pr, vl, f"inc-c-{i}", step=2)})   # every 2nd of 32 frames ~ 6.5/s
        source = "INCLUDE test clips (C = every 2nd of the 32 frames, ~6.5 frames/s)"
    else:
        root = a.videos
        files = sorted(os.path.join(r_, f) for r_, _, fs in os.walk(root) for f in fs if f.lower().endswith(VIDEO_EXT) and not f.startswith("._"))
        if not files:
            print("BLOCKED: no videos found in", root); return 2
        ex = Extractor()
        for j, f in enumerate(files):
            word = label_for(f, root, classes)
            rel = os.path.relpath(f, root)
            if word is None:
                rows.append({"video": rel, "word": None, "note": "file name is not a word in the model vocabulary - skipped"}); continue
            rec, lm, pr, vl = ex.run(f, 32)
            dur = ex.duration(f)
            asp = (rec.get("width") or 4) / float(rec.get("height") or 3)
            if rec["status"] != "OK" or vl == 0:
                rows.append({"video": rel, "word": word, "note": "no usable hand frames: " + rec["status"]}); continue
            row = {"video": rel, "word": word, "seconds": round(dur, 2) if dur else None, "hand_frames": round(rec["frames_any_hand"] / max(rec["sampled"], 1), 2),
                   "two_hand_frames": round(rec["frames_two_hands"] / max(rec["sampled"], 1), 2),
                   "A_top3": whole_clip(net, classes, lm, pr, vl, asp), "A_mirrored_top3": whole_clip(net, classes, *mirror(lm, pr), vl, asp), "B_live_words": live(lm, pr, vl, f"own-b-{j}")}
            n_c = max(2, int(round(dur / BROWSER_STEP_S))) if dur else 16
            _rc, lmc, prc, vlc = ex.run(f, n_c)
            row["C_live_words"] = live(lmc, prc, vlc, f"own-c-{j}"); row["C_frames"] = vlc
            rows.append(row)
            print(f"  {j + 1}/{len(files)} {rel}: A={row['A_top3'][0][0]} B={[w for w, _ in row['B_live_words']]} C={[w for w, _ in row['C_live_words']]}", flush=True)
        source = f"own videos in {root}"

    ok = [r for r in rows if "A_top3" in r]
    n = len(ok)
    if not n:
        for r in rows:
            print(f"  {r['video']}: {r.get('note')}")
        print("BLOCKED: no usable videos"); return 2
    pct = lambda k: round(100.0 * k / n, 1)
    s = {"source": source, "videos_used": n, "videos_skipped": len(rows) - n, "words": sorted({r["word"] for r in ok}),
         "A_whole_clip_top1_%": pct(sum(r["A_top3"][0][0] == r["word"] for r in ok)),
         "A_whole_clip_top3_%": pct(sum(r["word"] in [w for w, _ in r["A_top3"]] for r in ok)),
         "A_mirrored_top1_%": pct(sum(r["A_mirrored_top3"][0][0] == r["word"] for r in ok)),
         "B_live13fps_first_word_correct_%": pct(sum(bool(r["B_live_words"]) and r["B_live_words"][0][0] == r["word"] for r in ok)),
         "B_live13fps_no_word_%": pct(sum(not r["B_live_words"] for r in ok)),
         "C_live_browser_rate_first_word_correct_%": pct(sum(bool(r["C_live_words"]) and r["C_live_words"][0][0] == r["word"] for r in ok)),
         "C_live_browser_rate_no_word_%": pct(sum(not r["C_live_words"] for r in ok)),
         "mean_hand_frames": round(float(np.mean([r["hand_frames"] for r in ok])), 2),
         "live_settings": {"threshold": settings.SIGN_CONFIDENCE_THRESHOLD, "min_window": settings.SEQUENCE_MODEL_MIN_WINDOW, "both_hands_gate": settings.SEQUENCE_MODEL_MIN_BOTH_RATIO,
                           "min_motion": settings.SEQUENCE_MODEL_MIN_MOTION, "model_words": len(classes)}, "elapsed_s": round(time.time() - t0, 1)}
    print("\nvideo | word | A whole-clip top-3 | B live 13/s | C live 6.7/s")
    for r in rows:
        if "A_top3" not in r:
            print(f"  {r['video']}: {r['note']}"); continue
        mark = "OK " if r["A_top3"][0][0] == r["word"] else "-- "
        print(f"  {mark}{r['video']} | {r['word']} | {r['A_top3']} | {[w for w, _ in r['B_live_words']]} | {[w for w, _ in r['C_live_words']]}")
    out = Path(HERE).parent / "models" / "eval" / f"own_videos_{'include_check' if a.include_check else 'user'}_{time.strftime('%Y%m%dT%H%M%S')}.json"
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(json.dumps({**s, "rows": rows}, indent=1), encoding="utf-8")
    print("\nSUMMARY", json.dumps(s)); print("saved", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
