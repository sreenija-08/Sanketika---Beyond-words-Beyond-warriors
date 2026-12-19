"""Build the ISL Academy media from datasets already on this machine (no downloads).

    python scripts/build_academy_content.py [--words-only | --photos-only]

Outputs
- frontend/public/academy/media/<hash>.jpg  : ISLAN photos (two-handed alphabet A-Z, numbers 1-10), up to 2 signers each,
                                              EXIF-rotated, resized to 480 px, metadata stripped. The signing is unedited.
- frontend/public/academy/media/<hash>.json : hand-movement data (MediaPipe hand landmarks, x/y only) for each vocabulary
                                              word, up to 2 clips, from INCLUDE (CC BY 4.0) or ISL60 (MIT).
- app/data/academy_media.json               : which file belongs to which letter / number / word, with its source.

File names are content hashes, so a quiz image's name does not reveal its answer.
Clip choice for words follows scripts/export_sign_guide.py: clean TRAIN clips only, the deployed word model must agree
with the dataset label, and the clip with the most hand-visible frames wins.
"""
import argparse
import hashlib
import io
import json
import os
import re
import sys
import zipfile
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

DATA = Path(r"E:\sanketika\data")
OUT_DIR = BACKEND.parent / "frontend" / "public" / "academy" / "media"
MANIFEST = BACKEND / "app" / "data" / "academy_media.json"


def _write(content: bytes, ext: str) -> str:
    name = hashlib.sha256(content).hexdigest()[:16] + ext
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / name).write_bytes(content)
    return f"/academy/media/{name}"


def build_photos(manifest: dict) -> None:
    from PIL import Image, ImageOps
    from app.services.academy_content import LETTERS, NUMBERS

    d = np.load(DATA / "islan" / "islan_landmarks.npz")
    zf = zipfile.ZipFile(DATA / "islan" / "Multi-Signers.zip")
    names = set(zf.namelist())
    cands = {}
    for label, signer, present, src in zip(d["label"], d["signer"], d["present"], d["source_file"]):
        label, signer, src = str(label), str(signer), str(src)
        base = src.rsplit("/", 1)[-1]
        if label in LETTERS:
            # Uppercase file names (and Signer_1's Double_Handed folder) are the two-handed alphabet; lowercase = one-handed variant.
            if not base[0].isupper() or "Single_Handed" in src:
                continue
        elif label not in NUMBERS:
            continue
        if src not in names or int(present.sum()) == 0:
            continue
        cands.setdefault(label, []).append((int(present.sum()), "(1)" not in base, signer, src))
    out = {"letters": {}, "numbers": {}}
    for label in LETTERS + NUMBERS:
        picked, signers = [], set()
        for hands, original, signer, src in sorted(cands.get(label, []), key=lambda c: (-c[0], -c[1], c[2])):
            if signer in signers:
                continue
            img = ImageOps.exif_transpose(Image.open(io.BytesIO(zf.read(src)))).convert("RGB")
            if img.height > img.width:
                # ISLAN's portrait photos (signers 1-5) are stored sideways with no EXIF rotation. A quarter turn
                # counter-clockwise makes every one of them upright (checked by eye on a contact sheet of all 72 photos).
                img = img.rotate(90, expand=True)
            img.thumbnail((480, 480))
            buf = io.BytesIO()
            img.save(buf, "JPEG", quality=82, optimize=True)        # no EXIF is written
            picked.append({"url": _write(buf.getvalue(), ".jpg"), "signer": signer.replace("_", " "), "source": "islan",
                           "original_file": src, "width": img.width, "height": img.height})
            signers.add(signer)
            if len(picked) == 2:
                break
        out["letters" if label in LETTERS else "numbers"][label] = picked
        print(f"{label}: {len(picked)} photo(s)", flush=True)
    manifest.update(out)


def build_words(manifest: dict) -> None:
    import glob
    from app.core.config import settings
    settings.USE_PERSONAL_WORD_MODEL = False
    from app.services.academy_content import VOCABULARY
    from app.services.sign_service import sign_service
    from scripts.eval_own_videos import whole_clip
    from scripts.train_include_landmarks import clean_label, load_records

    clf = sign_service.pytorch_classifier
    wanted = {label for cat in VOCABULARY for label, _ in cat["words"]}
    cands = {w: [] for w in wanted}
    clips = {}

    d = np.load(DATA / "include_full" / "landmarks.npz")
    idx = json.loads((DATA / "include_full" / "landmarks_index.json").read_text(encoding="utf-8"))["clips"]
    recs = load_records(DATA / "include_full" / "include_full_records.jsonl")
    LM, PR, VL = d["landmarks"], d["present"], d["valid_len"]
    for i, cid in enumerate(str(x) for x in d["clip_id"]):
        r = recs.get(cid.split("::", 1)[1])
        if not r or r["status"] != "clean" or r["official_split"] != "train":
            continue
        w = clean_label(r["label"])
        if w not in cands or int(VL[i]) < 16:
            continue
        vl = int(VL[i])
        meta = idx[i]
        top = whole_clip(clf.model, clf.classes, LM[i], PR[i], vl, (meta.get("width") or 1920) / float(meta.get("height") or 1080))
        if top[0][0] != w:
            continue
        cover = float(PR[i][:vl].any(1).mean())
        key = ("include", i)
        clips[key] = (LM[i][:vl], PR[i][:vl], meta)
        cands[w].append((top[0][1] * cover, key))

    z = np.load(DATA / "isl60" / "isl60_landmarks.npz")
    XL, XP, XV, Xy, Xs, XA, XC = z["landmarks"], z["present"], z["valid_len"], z["label"], z["split"], z["aspect"], z["clip_id"]
    vmeta = {}
    for f in glob.glob(r"E:\sanketika\cloud_datasets\stage3a_reports\kaggle_3a6\part*\stage3a6\s6_index.jsonl"):
        for line in open(f, encoding="utf-8"):
            e = json.loads(line)
            vmeta[e["file"]] = e
    for i in range(len(Xy)):
        w = str(Xy[i])
        if w not in cands or str(Xs[i]) != "train" or "_tilt" in str(XC[i]) or int(XV[i]) < 16:
            continue
        vl = int(XV[i])
        top = whole_clip(clf.model, clf.classes, XL[i], XP[i], vl, float(XA[i]))
        if top[0][0] != w:
            continue
        cover = float(XP[i][:vl].any(1).mean())
        key = ("isl60", i)
        clips[key] = (XL[i][:vl], XP[i][:vl], vmeta.get(str(XC[i]), {}))
        cands[w].append((top[0][1] * cover, key))

    out = {}
    for w in sorted(wanted):
        best = sorted(cands[w], key=lambda c: -c[0])[:2]
        examples = []
        for score, key in best:
            lm, pr, meta = clips[key]
            frames = [[[round(float(v), 3) for p in lm[t, s] for v in p[:2]] if pr[t, s] else None for s in (0, 1)] for t in range(len(lm))]
            dur = (meta["frames_reported"] / meta["fps"]) if meta.get("fps") and meta.get("frames_reported") else 2.5
            examples.append({"frames": frames, "seconds": round(dur, 2), "w": meta.get("width") or 1920, "h": meta.get("height") or 1080,
                             "source": key[0]})
        if examples:
            blob = json.dumps({"examples": examples}, separators=(",", ":")).encode("utf-8")
            out[w] = {"url": _write(blob, ".json"), "examples": len(examples), "sources": sorted({e["source"] for e in examples})}
        print(f"{w}: {len(cands[w])} usable clips, kept {len(examples)}", flush=True)
    manifest["words"] = out


def build_phrase_videos(manifest: dict) -> None:
    """Copies each Scenario Assist sentence video (and poster) under a content-hash name, so a quiz video's file name
    (e.g. help_me.mp4) does not give the answer away. The files are byte-identical copies."""
    catalog = json.loads((BACKEND / "app" / "data" / "isl_video_catalog.json").read_text(encoding="utf-8"))
    public = BACKEND.parent / "frontend" / "public"
    out = {}
    for v in catalog["videos"]:
        recs = []
        for r in v["recordings"]:
            video = (public / r["video_url"].lstrip("/")).read_bytes()
            poster = (public / r["poster_url"].lstrip("/")).read_bytes()
            recs.append({"video_url": _write(video, ".mp4"), "poster_url": _write(poster, ".jpg")})
        out[v["id"]] = recs
    manifest["phrase_videos"] = out
    print("phrase videos:", sum(len(r) for r in out.values()), flush=True)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--words-only", action="store_true")
    ap.add_argument("--photos-only", action="store_true")
    a = ap.parse_args(argv)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8")) if MANIFEST.exists() else {}
    if not a.words_only:
        build_photos(manifest)
    if not a.photos_only:
        build_words(manifest)
    build_phrase_videos(manifest)
    manifest["generated_by"] = "backend/scripts/build_academy_content.py"
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False), encoding="utf-8")
    used = {e["url"].rsplit("/", 1)[-1] for k in ("letters", "numbers") for v in manifest.get(k, {}).values() for e in v}
    used |= {v["url"].rsplit("/", 1)[-1] for v in manifest.get("words", {}).values()}
    used |= {u.rsplit("/", 1)[-1] for recs in manifest.get("phrase_videos", {}).values() for r in recs for u in (r["video_url"], r["poster_url"])}
    for f in OUT_DIR.iterdir():                      # remove media from earlier runs that the manifest no longer uses
        if f.name not in used:
            f.unlink()
    print("saved", MANIFEST, "files:", len(used))
    return 0


if __name__ == "__main__":
    sys.exit(main())
