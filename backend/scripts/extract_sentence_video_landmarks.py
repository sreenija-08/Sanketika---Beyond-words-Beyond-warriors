"""Hand landmarks for SENTENCE videos (ISL-CSLTR, ISLVT). Uses the Stage 3A-4 per-clip code unchanged (process_video / assign_slots: same MediaPipe
HandLandmarker file, verified by SHA-256, same Left/Right slots, frames capped at 960 px) - only the number of evenly sampled frames is larger,
because a sentence lasts several seconds (default 96 instead of 32 for one word).

    python -I extract_sentence_video_landmarks.py --src DIR --out FILE.npz [--n-frames 96] [--workers 10]

Output (numbers only): landmarks (N,T,2,21,3), present, handedness_score, valid_len, source_file (relative path), fps, frames_reported, status;
plus FILE_report.json. Labels are NOT assigned here: the source path is kept so labels come from each dataset's own annotation.
"""
import argparse, hashlib, importlib.util, json, os, sys, time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
MODEL = os.path.abspath(os.path.join(HERE, "..", "models", "hand_landmarker.task"))
MODEL_SHA256 = "fbc2a30080c3c557093b5ddfc334698132eb341044ccee322ccf8bcf3607cde1"
EXTRACTOR = os.path.abspath(os.path.join(HERE, "..", "..", "cloud_datasets", "stage3a4", "stage3a4_extractor.py"))
VIDEO_EXT = (".mov", ".mp4", ".avi", ".mkv", ".m4v", ".mpg", ".mpeg", ".wmv", ".webm")
_W = {}


def _init(n_frames):
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
    spec = importlib.util.spec_from_file_location("s4x", EXTRACTOR)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    m.N_FRAMES = n_frames
    import cv2, mediapipe as mp
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    lm = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(base_options=mpt.BaseOptions(model_asset_path=MODEL), running_mode=vision.RunningMode.IMAGE,
                                                   num_hands=2, min_hand_detection_confidence=0.5, min_hand_presence_confidence=0.5, min_tracking_confidence=0.5))
    _W.update(m=m, cv2=cv2, mp=mp, lm=lm)


def _one(path):
    m = _W["m"]
    try:
        rec, lm, pr, sc, vl = m.process_video(_W["cv2"], np, _W["mp"], _W["lm"], path)
    except Exception as e:  # noqa: BLE001
        T = m.N_FRAMES
        rec, lm, pr, sc, vl = {"status": "EXCEPTION_" + type(e).__name__}, np.zeros((T, 2, 21, 3), np.float32), np.zeros((T, 2), np.uint8), np.zeros((T, 2), np.float32), 0
    return path, rec, lm, pr, sc, vl


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--n-frames", type=int, default=96); ap.add_argument("--workers", type=int, default=10)
    a = ap.parse_args(argv)
    if hashlib.sha256(open(MODEL, "rb").read()).hexdigest() != MODEL_SHA256:
        print("FINAL BLOCKED: hand model SHA-256 differs"); return 2
    files = sorted(os.path.join(r, f) for r, _, fs in os.walk(a.src) for f in fs if f.lower().endswith(VIDEO_EXT) and not f.startswith("._"))
    print("videos", len(files), flush=True)
    t0 = time.time(); out = {}
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(a.n_frames,)) as ex:
        for k, r in enumerate(ex.map(_one, files, chunksize=2), 1):
            out[r[0]] = r
            if k % 25 == 0:
                print("progress", k, "of", len(files), round(time.time() - t0), "s", flush=True)
    rows = [out[p] for p in files]
    rel = [os.path.relpath(p, a.src).replace("\\", "/") for p in files]
    np.savez_compressed(a.out, landmarks=np.stack([r[2] for r in rows]).astype(np.float32), present=np.stack([r[3] for r in rows]), handedness_score=np.stack([r[4] for r in rows]),
                        valid_len=np.asarray([r[5] for r in rows], np.int16), source_file=np.asarray(rel), fps=np.asarray([r[1].get("fps") or 0 for r in rows], np.float32),
                        frames_reported=np.asarray([r[1].get("frames_reported") or 0 for r in rows], np.int32), status=np.asarray([r[1].get("status") for r in rows]),
                        slot_order=np.asarray(["Left", "Right"]), n_frames=np.asarray(a.n_frames))
    cover = [r[1]["frames_any_hand"] / r[1]["sampled"] for r in rows if r[1].get("sampled")]
    rep = {"videos": len(files), "n_frames": a.n_frames, "status_counts": dict(Counter(r[1].get("status") for r in rows)), "elapsed_s": round(time.time() - t0, 1),
           "median_hand_frame_coverage": round(float(np.median(cover)), 3) if cover else None, "videos_with_coverage_ge_50pct": sum(c >= 0.5 for c in cover),
           "median_duration_s": round(float(np.median([r[1]["frames_reported"] / r[1]["fps"] for r in rows if r[1].get("fps") and r[1].get("frames_reported")] or [0])), 2),
           "model_sha256": MODEL_SHA256, "per_clip_code": "cloud_datasets/stage3a4/stage3a4_extractor.py::process_video (unchanged)", "note": "Numbers only; no frames stored."}
    json.dump(rep, open(os.path.splitext(a.out)[0] + "_report.json", "w", encoding="utf-8"), indent=2)
    print("FINAL", json.dumps(rep), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
