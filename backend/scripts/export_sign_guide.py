"""Build frontend/public/sign-practice.html: animated hand skeletons of how the INCLUDE signers performed each word (the version the word model learned).

    python -I scripts/export_sign_guide.py [--words "Pant,sick,..."] [--per-word 2]

For each word the clearest TRAIN clips are chosen (word model right, highest confidence, most frames with a hand). Only MediaPipe hand landmarks are stored
(x, y rounded to 3 decimals); no video frames or faces. Shown mirrored, so the viewer copies it like a mirror.
"""
import argparse, json, os, sys
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
WORDS = ["Pant", "Bedroom", "cool", "Medicine", "tall", "Location", "healthy", "wet", "Truck", "Spring", "Hospital", "Student", "Job", "Energy", "Clock", "University", "Patient", "Son", "sick", "Computer", "Telephone",
         "Hello", "Thank you", "What is your Name", "Fever", "Injury", "Drink", "Come", "Give", "Cook", "Wrong", "Maybe", "Exam", "Tea", "Busy", "Hug"]
TEMPLATE = Path(HERE) / "sign_guide_template.html"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--words", default=",".join(WORDS)); ap.add_argument("--per-word", type=int, default=2)
    ap.add_argument("--landmarks", default=r"E:\sanketika\data\include_full\landmarks.npz"); ap.add_argument("--index", default=r"E:\sanketika\data\include_full\landmarks_index.json")
    ap.add_argument("--records", default=r"E:\sanketika\data\include_full\include_full_records.jsonl")
    ap.add_argument("--extra", default=r"E:\sanketika\data\isl60\isl60_landmarks.npz", help="merged ISL60 file; its TRAIN originals are used too")
    ap.add_argument("--out", default=os.path.abspath(os.path.join(HERE, "..", "..", "frontend", "public", "sign-practice.html")))
    a = ap.parse_args(argv)
    from app.core.config import settings
    settings.USE_PERSONAL_WORD_MODEL = False
    from app.services.sign_service import sign_service
    from scripts.eval_own_videos import whole_clip
    from scripts.train_include_landmarks import clean_label, load_records
    clf = sign_service.pytorch_classifier
    words = [w.strip() for w in a.words.split(",")]
    d = np.load(a.landmarks); idx = json.loads(Path(a.index).read_text(encoding="utf-8"))["clips"]; recs = load_records(a.records)
    cands = {w: [] for w in words}
    LM, PR, VL = d["landmarks"], d["present"], d["valid_len"]
    for i, cid in enumerate(str(x) for x in d["clip_id"]):
        r = recs.get(cid.split("::", 1)[1])
        if not r or r["status"] != "clean" or r["official_split"] != "train":
            continue
        w = clean_label(r["label"])
        if w not in cands:
            continue
        vl = int(VL[i]); pr = PR[i][:vl]
        if vl < 16:
            continue
        top = whole_clip(clf.model, clf.classes, LM[i], PR[i], vl, (idx[i].get("width") or 1920) / float(idx[i].get("height") or 1080))
        if top[0][0] != w:
            continue
        cover = float(pr.any(1).mean())
        cands[w].append((top[0][1] * cover, i, top[0][1], cover))
    src = {}
    if a.extra and os.path.exists(a.extra):
        z = np.load(a.extra); XL, XP, XV, Xy, Xs, XA, XC = z["landmarks"], z["present"], z["valid_len"], z["label"], z["split"], z["aspect"], z["clip_id"]
        import glob
        vmeta = {}
        for f in glob.glob(r"E:\sanketika\cloud_datasets\stage3a_reports\kaggle_3a6\part*\stage3a6\s6_index.jsonl"):
            for line in open(f, encoding="utf-8"):
                e = json.loads(line); vmeta[e["file"]] = e
        for i in range(len(Xy)):
            w = str(Xy[i])
            if w not in cands or str(Xs[i]) != "train" or "_tilt" in str(XC[i]) or int(XV[i]) < 16:
                continue
            top = whole_clip(clf.model, clf.classes, XL[i], XP[i], int(XV[i]), float(XA[i]))
            if top[0][0] != w:
                continue
            cover = float(XP[i][: int(XV[i])].any(1).mean())
            key = 100000 + i
            src[key] = (XL[i], XP[i], int(XV[i]), vmeta.get(str(XC[i]), {}))
            cands[w].append((top[0][1] * cover, key, top[0][1], cover))
    out = []
    for w in words:
        best = sorted(cands[w], reverse=True)[: a.per_word]
        examples = []
        for _, i, conf, cover in best:
            if i in src:
                xl, xp, vl, meta = src[i]; lm, pr = xl[:vl], xp[:vl]
            else:
                vl = int(VL[i]); lm = LM[i][:vl]; pr = PR[i][:vl]; meta = idx[i]
            frames = [[[round(float(v), 3) for p in lm[t, s] for v in p[:2]] if pr[t, s] else None for s in (0, 1)] for t in range(vl)]
            dur = (meta["frames_reported"] / meta["fps"]) if meta.get("fps") and meta.get("frames_reported") else 2.5
            examples.append({"frames": frames, "seconds": round(dur, 2), "w": meta.get("width") or 1920, "h": meta.get("height") or 1080,
                             "confidence": round(conf, 2), "both_hands": round(float(pr.all(1).mean()), 2)})
        if examples:
            out.append({"word": w, "examples": examples})
        print(f"{w}: {len(cands[w])} usable train clips, kept {len(examples)}", flush=True)
    html = TEMPLATE.read_text(encoding="utf-8").replace("/*__SIGN_DATA__*/[]", json.dumps(out, separators=(",", ":")))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(html, encoding="utf-8")
    print("saved", a.out, round(len(html) / 1024), "KB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
