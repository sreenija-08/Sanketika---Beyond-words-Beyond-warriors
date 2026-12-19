"""Extract two-hand MediaPipe landmarks from the ISL Hand Gesture Dataset (Mendeley 10.17632/n34wm8sb3x.1, NIT Rourkela, CC BY 4.0; 26 letters x 550 images).

Input: the images unpacked from "ISL custom Data.rar" into --src (the label is the image's parent folder name, A-Z). Uses the app's own LandmarkExtractor,
exactly like scripts/extract_islan_landmarks.py (same scales, same Left/Right slots), so the numbers are comparable with ISLAN and the live app.
Output (numbers only): isl_hand_gesture_landmarks.npz + _report.json in --out-dir. The dataset page gives NO signer IDs, so any score computed inside
this dataset is NOT signer-independent; the honest test is on ISLAN (different people, different camera).
"""
import argparse, json, os, sys, time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
MAX_SIDES = (1280, 1920, 640)
IMG_EXT = (".jpg", ".jpeg", ".png", ".bmp")
FALLBACK_PAD, FALLBACK_CONF = 0.5, 0.3    # these photos are tight crops against a skin-coloured curtain: at the app's settings MediaPipe finds ~4% of hands
_EX = None
_EX_LOW = None


def _init():
    global _EX, _EX_LOW
    from app.utils.landmark_extractor import LandmarkExtractor
    _EX = LandmarkExtractor(static_image_mode=True, max_num_hands=2)
    assert _EX.is_image_extraction_ready, _EX.init_error
    # Fallback: the SAME extraction code (same slot assignment), only the detector thresholds are lower. Used only when the app settings found nothing.
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    _EX_LOW = LandmarkExtractor(static_image_mode=True, max_num_hands=2)
    model = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models", "hand_landmarker.task"))
    _EX_LOW.hand_landmarker = vision.HandLandmarker.create_from_options(vision.HandLandmarkerOptions(
        base_options=mpt.BaseOptions(model_asset_path=model), running_mode=vision.RunningMode.IMAGE, num_hands=2,
        min_hand_detection_confidence=FALLBACK_CONF, min_hand_presence_confidence=FALLBACK_CONF, min_tracking_confidence=0.5))


def _one(path):
    import cv2
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    lm = np.zeros((2, 21, 3), np.float32); pr = np.zeros(2, np.uint8); sc = np.zeros(2, np.float32)
    if img is None:
        return path, lm, pr, sc, (0, 0), -1
    h, w = img.shape[:2]
    for side in MAX_SIDES:
        s = side / float(max(h, w))
        im = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else img
        res = _EX.extract_two_hands(im)
        if res.detected:
            for slot, pts in ((0, res.left_hand), (1, res.right_hand)):
                if pts and len(pts) == 21:
                    lm[slot] = np.asarray([[p["x"], p["y"], p["z"]] for p in pts], np.float32); pr[slot] = 1
                    sc[slot] = float(res.handedness_scores.get("Left" if slot == 0 else "Right", 0.0))
            return path, lm, pr, sc, (h, w), side
    p = int(FALLBACK_PAD * max(h, w))
    padded = cv2.copyMakeBorder(img, p, p, p, p, cv2.BORDER_REPLICATE)
    res = _EX_LOW.extract_two_hands(padded)
    if res.detected:
        H, W = padded.shape[:2]
        for slot, pts in ((0, res.left_hand), (1, res.right_hand)):
            if pts and len(pts) == 21:      # map back to the original image's normalised frame (z scales with width, like x)
                lm[slot] = np.asarray([[(q["x"] * W - p) / w, (q["y"] * H - p) / h, q["z"] * W / w] for q in pts], np.float32); pr[slot] = 1
                sc[slot] = float(res.handedness_scores.get("Left" if slot == 0 else "Right", 0.0))
        return path, lm, pr, sc, (h, w), -2
    return path, lm, pr, sc, (h, w), 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True); ap.add_argument("--out-dir", default=r"E:\sanketika\data\isl_hand_gesture")
    ap.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2)); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)
    files = sorted(os.path.join(r, f) for r, _, fs in os.walk(a.src) for f in fs if f.lower().endswith(IMG_EXT) and not f.startswith("._"))
    if a.limit:
        files = files[::max(1, len(files) // a.limit)][:a.limit]
    labels = [os.path.basename(os.path.dirname(p)).strip().upper() for p in files]
    print("images", len(files), "classes", len(set(labels)), dict(Counter(labels)), flush=True)
    t0 = time.time(); out = {}
    with ProcessPoolExecutor(a.workers, initializer=_init) as ex:
        for k, r in enumerate(ex.map(_one, files, chunksize=16)):
            out[r[0]] = r
            if (k + 1) % 500 == 0:
                print("progress", k + 1, "of", len(files), round(time.time() - t0), "s", flush=True)
    rows = [out[p] for p in files]
    pres = np.stack([r[2] for r in rows]); det = pres.any(1)
    rel = [os.path.relpath(p, a.src).replace("\\", "/") for p in files]
    npz = os.path.join(a.out_dir, "isl_hand_gesture_landmarks.npz")
    np.savez_compressed(npz, landmarks=np.stack([r[1] for r in rows]), present=pres, handedness_score=np.stack([r[3] for r in rows]),
                        label=np.asarray(labels), img_hw=np.asarray([r[4] for r in rows], np.int32), source_file=np.asarray(rel), scale_used=np.asarray([r[5] for r in rows], np.int16))
    lab = np.asarray(labels)
    rep = {"source": "ISL Hand Gesture Dataset, Mendeley 10.17632/n34wm8sb3x.1 (CC BY 4.0)", "images": len(files), "hand_detected": int(det.sum()),
           "two_hands": int((pres.sum(1) == 2).sum()), "found_by_fallback": int(sum(1 for r in rows if r[5] == -2)),
           "fallback": {"pad_fraction": FALLBACK_PAD, "detection_confidence": FALLBACK_CONF}, "decode_failed": int(sum(1 for r in rows if r[5] == -1)), "elapsed_s": round(time.time() - t0, 1),
           "by_label_detected_two_total": {l: [int(det[lab == l].sum()), int((pres[lab == l].sum(1) == 2).sum()), int((lab == l).sum())] for l in sorted(set(labels))},
           "image_sizes": dict(Counter("%dx%d" % (r[4][1], r[4][0]) for r in rows).most_common(5)),
           "note": "Numbers only; no image data is stored. No signer IDs are published for this dataset."}
    json.dump(rep, open(os.path.join(a.out_dir, "isl_hand_gesture_landmarks_report.json"), "w", encoding="utf-8"), indent=2)
    print("FINAL", json.dumps({k: rep[k] for k in ("images", "hand_detected", "two_hands", "found_by_fallback", "decode_failed", "elapsed_s", "image_sizes")}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
