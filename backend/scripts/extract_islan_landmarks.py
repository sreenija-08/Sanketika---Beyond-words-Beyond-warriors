"""Extract two-hand MediaPipe landmarks from the ISLAN image set (Track A: alphabet + digits) using the app's own LandmarkExtractor.

Reads E:\\sanketika\\data\\islan\\Multi-Signers.zip IN MEMORY (nothing is extracted to disk) and joins each image to the official label CSV
(Dataset_ISLAN_MultiSigner.csv: Signer, Sign File, Label). Multi-Signers is the only ISLAN archive with signer IDs; Alphabets.zip and Numbers.zip are
byte-identical copies of images inside it (checked by CRC32+size), so they are NOT read again (that would double-count images).
Videos (J and Z motion signs, 24 .mp4) are skipped: this is the static image track.
Output (numbers only): islan_landmarks.npz + islan_landmarks_report.json next to the zip. Licence: CC BY 4.0 (ISLAN, Mendeley DOI 10.17632/rc349j45m5.1).
"""
import argparse, csv, io, json, os, re, sys, zipfile
from collections import Counter, defaultdict
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

MAX_SIDES = (1280, 1920, 640)       # first scale is the default; the others are only tried when no hand is found


def hands_to_arrays(res):
    lm = np.zeros((2, 21, 3), np.float32); present = np.zeros(2, np.uint8); score = np.zeros(2, np.float32)
    for slot, pts in ((0, res.left_hand), (1, res.right_hand)):
        if pts and len(pts) == 21:
            lm[slot] = np.asarray([[p["x"], p["y"], p["z"]] for p in pts], np.float32); present[slot] = 1
            score[slot] = float(res.handedness_scores.get("Left" if slot == 0 else "Right", 0.0))
    return lm, present, score


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--islan-dir", default=r"E:\sanketika\data\islan"); ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)
    import cv2
    from app.utils.landmark_extractor import LandmarkExtractor
    ex = LandmarkExtractor(static_image_mode=True, max_num_hands=2)
    assert ex.is_image_extraction_ready, ex.init_error
    rows = list(csv.reader(io.StringIO(open(os.path.join(a.islan_dir, "Dataset_ISLAN_MultiSigner.csv"), encoding="utf-8-sig").read())))[1:]
    lab = {(r[0].strip(), r[1].strip()): r[2].strip() for r in rows if len(r) >= 3}
    zf = zipfile.ZipFile(os.path.join(a.islan_dir, "Multi-Signers.zip"))
    members = [i for i in zf.infolist() if not i.is_dir() and i.filename.lower().endswith(".jpg") and not os.path.basename(i.filename).startswith("._")]
    if a.limit:
        members = members[:a.limit]
    out = defaultdict(list); unmatched = []; stats = Counter()
    names = {(i.filename.split("/")[1], os.path.basename(i.filename)) for i in members}      # exact (signer, file name) pairs present in the zip
    for k, info in enumerate(members):
        parts = info.filename.split("/")
        signer, fname = parts[1], parts[-1]
        label, source = lab.get((signer, fname)), "csv_exact"
        if label is None:
            # Files like "A2(1).jpg" are copies renamed when a case-insensitive filesystem met "a2.jpg" and "A2.jpg". Accept the CSV row "A2.jpg" ONLY when the zip has
            # no member with that exact name (so the mapping cannot be ambiguous). Verified offline: every CSV image row is then used exactly once.
            m = re.fullmatch(r"(.*)\(\d+\)\.jpg", fname)
            base_name = (m.group(1) + ".jpg") if m else None
            if base_name and (signer, base_name) in lab and (signer, base_name) not in names:
                label, source = lab[(signer, base_name)], "csv_via_renamed_copy"
        if label is None:
            unmatched.append(info.filename); stats["no_label_in_csv"] += 1; continue
        img = cv2.imdecode(np.frombuffer(zf.read(info), np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            stats["decode_failed"] += 1; continue
        h, w = img.shape[:2]; res = None; used = None      # h, w AFTER cv2 applied any EXIF rotation: the landmark coordinates refer to this frame
        for side in MAX_SIDES:
            s = side / float(max(h, w)); im = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))), interpolation=cv2.INTER_AREA) if s < 1 else img
            res = ex.extract_two_hands(im)
            if res.detected:
                used = side; break
        lm, pr, sc = hands_to_arrays(res) if res and res.detected else (np.zeros((2, 21, 3), np.float32), np.zeros(2, np.uint8), np.zeros(2, np.float32))
        sub = parts[2] if len(parts) > 3 else ""
        variant = "number" if "Number" in sub else ("double" if "Double" in sub else ("single" if "Single" in sub else "unknown"))
        out["landmarks"].append(lm); out["present"].append(pr); out["score"].append(sc); out["signer"].append(signer); out["label"].append(label)
        out["variant"].append(variant); out["hw"].append((h, w)); out["label_source"].append(source); out["file"].append(info.filename); out["scale_used"].append(used or 0)
        stats["detected" if used else "no_hand_detected"] += 1
        if (k + 1) % 25 == 0:
            print("progress", k + 1, "of", len(members), dict(stats), flush=True)
    n = len(out["label"])
    npz = os.path.join(a.islan_dir, "islan_landmarks.npz")
    np.savez_compressed(npz, landmarks=np.stack(out["landmarks"]), present=np.stack(out["present"]), handedness_score=np.stack(out["score"]), signer=np.asarray(out["signer"]),
                        label=np.asarray(out["label"]), variant=np.asarray(out["variant"]), label_source=np.asarray(out["label_source"]), img_hw=np.asarray(out["hw"], np.int32), source_file=np.asarray(out["file"]), scale_used=np.asarray(out["scale_used"], np.int16))
    pr = np.stack(out["present"]); det = pr.any(1)
    by_signer = {s: [int(det[np.asarray(out["signer"]) == s].sum()), int((np.asarray(out["signer"]) == s).sum())] for s in sorted(set(out["signer"]))}
    by_label = {l: [int(det[np.asarray(out["label"]) == l].sum()), int((np.asarray(out["label"]) == l).sum())] for l in sorted(set(out["label"]))}
    rep = {"source": "ISLAN Multi-Signers.zip (CC BY 4.0, Mendeley rc349j45m5)", "images_in_zip": len(members), "kept": n, "unmatched_in_csv": unmatched[:20], "stats": dict(stats),
           "hand_detected": int(det.sum()), "two_hands": int((pr.sum(1) == 2).sum()), "by_signer_detected_total": by_signer, "by_label_detected_total": by_label,
           "variants": dict(Counter(out["variant"])), "label_sources": dict(Counter(out["label_source"])), "note": "Numbers only; no image data is stored."}
    json.dump(rep, open(os.path.join(a.islan_dir, "islan_landmarks_report.json"), "w", encoding="utf-8"), indent=2)
    print("FINAL", json.dumps({k: rep[k] for k in ("images_in_zip", "kept", "hand_detected", "two_hands", "stats", "variants")}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
