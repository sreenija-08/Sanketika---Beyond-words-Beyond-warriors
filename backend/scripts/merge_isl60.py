"""Merge the Stage 3A-6 Kaggle outputs (hand landmarks of prasadshet/indian-sign-language-video-dataset, MIT) into one training file.

    python -I scripts/merge_isl60.py [--src E:/sanketika/cloud_datasets/stage3a_reports/kaggle_3a6] [--out E:/sanketika/data/isl60]

* Label = the folder the video is in, under Video_Dataset/. The "Sample Videos" folder is EXCLUDED (it may duplicate training videos).
* Words are matched to the INCLUDE vocabulary case-insensitively (and via a few explicit aliases), so the same sign shares one class.
* Split: stratified 70 / 15 / 15 per word, fixed seed. The dataset has no signer IDs (4 contributors), so it is NOT signer-independent.
* Clips with fewer than 2 frames with a hand are dropped (reported).
Output: <out>/isl60_landmarks.npz (landmarks, present, valid_len, label, split, aspect, clip_id) and <out>/isl60_report.json.
"""
import argparse, glob, json, os, re, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ALIASES = {"thankyou": "Thank you", "thank you": "Thank you", "goodmorning": "Good Morning", "good morning": "Good Morning", "howareyou": "How are you",
           "good night": "Good night", "goodnight": "Good night", "good afternoon": "Good afternoon", "good evening": "Good evening"}


def norm(s):
    return re.sub(r"[^a-z ]", "", s.lower().replace("_", " ").replace("-", " ")).strip()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", default=r"E:\sanketika\cloud_datasets\stage3a_reports\kaggle_3a6")
    ap.add_argument("--out", default=r"E:\sanketika\data\isl60")
    ap.add_argument("--include-vocab", default=os.path.join(HERE, "..", "app", "ml", "word_categories.json"))
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    vocab = list(json.loads(Path(a.include_vocab).read_text(encoding="utf-8"))["categories"])
    by_norm = {norm(w): w for w in vocab}
    files = sorted(glob.glob(os.path.join(a.src, "part*", "**", "lm_p*_*.npz"), recursive=True))
    files = [f for f in files if ".bak-" not in f]
    if not files:
        raise SystemExit(f"no lm_p*_*.npz under {a.src}")
    L, P, V, lab, cid, asp, grp, tilt = [], [], [], [], [], [], [], []
    rep = {"files": len(files), "excluded_sample_videos": 0, "dropped_few_hand_frames": 0, "outside_video_dataset": 0}
    for f in files:
        z = np.load(f)
        LM, PR, VL, CI, W, H = z["landmarks"], z["present"], z["valid_len"], [str(x) for x in z["clip_id"]], z["width"], z["height"]
        for i, c in enumerate(CI):
            parts = c.split("/")
            if any(p.lower().startswith("sample") for p in parts):
                rep["excluded_sample_videos"] += 1; continue
            if "Video_Dataset" not in parts:
                rep["outside_video_dataset"] += 1; continue
            word_dir = parts[-2]                                   # the file's own folder (the dataset nests Video_Dataset/Video_Dataset/<word>/)
            if word_dir == "Video_Dataset":
                rep["outside_video_dataset"] += 1; continue
            vl = int(VL[i])
            if vl < 2 or int(PR[i][:vl].any(1).sum()) < 2:
                rep["dropped_few_hand_frames"] += 1; continue
            n = norm(word_dir)
            word = ALIASES.get(n) or by_norm.get(n) or by_norm.get(n.replace(" ", "")) or word_dir.strip().replace("_", " ")
            L.append(LM[i]); P.append(PR[i]); V.append(vl); lab.append(word); cid.append(c)
            base = re.sub(r"_(left|right)_tilt(?=\.\w+$)", "", parts[-1]); grp.append(word + "/" + base); tilt.append(base != parts[-1])
            asp.append(float(W[i]) / float(H[i]) if W[i] and H[i] else 16 / 9)
    rng = np.random.default_rng(a.seed)
    split = np.empty(len(lab), dtype=object)
    # split by RECORDING (an original and its left/right tilted copies always stay together); val/test keep only the original recording
    rec_of_word = defaultdict(list)
    for g in sorted(set(grp)):
        rec_of_word[g.split("/", 1)[0]].append(g)
    side = {}
    for w, gs in rec_of_word.items():
        gs = list(rng.permutation(gs)); n = len(gs)
        nte = max(1, round(0.15 * n)) if n >= 5 else 0
        nva = max(1, round(0.15 * n)) if n >= 5 else 0
        for j, g in enumerate(gs):
            side[g] = "test" if j < nte else ("val" if j < nte + nva else "train")
    for i in range(len(lab)):
        sp = side[grp[i]]
        split[i] = "drop" if (sp != "train" and tilt[i]) else sp
    keep_i = [i for i in range(len(lab)) if split[i] != "drop"]
    rep["tilted_copies_dropped_from_val_test"] = len(lab) - len(keep_i)
    L, P, V, lab, cid, asp, split = [L[i] for i in keep_i], [P[i] for i in keep_i], [V[i] for i in keep_i], [lab[i] for i in keep_i], [cid[i] for i in keep_i], \
        [asp[i] for i in keep_i], split[keep_i]
    rep["recordings"] = len(set(grp))
    os.makedirs(a.out, exist_ok=True)
    np.savez_compressed(os.path.join(a.out, "isl60_landmarks.npz"), landmarks=np.stack(L).astype(np.float32), present=np.stack(P).astype(np.uint8),
                        valid_len=np.asarray(V, np.int16), label=np.asarray(lab), split=np.asarray(split.astype(str)), aspect=np.asarray(asp, np.float32),
                        clip_id=np.asarray(cid))
    cnt = Counter(lab)
    rep.update({"clips": len(lab), "words": len(cnt), "per_word": dict(sorted(cnt.items())), "split": dict(Counter(split.tolist())),
                "words_shared_with_include": sorted(w for w in cnt if w in vocab), "new_words": sorted(w for w in cnt if w not in vocab),
                "source": "Kaggle prasadshet/indian-sign-language-video-dataset (MIT); landmarks by Stage 3A-6 (same per-clip code as INCLUDE)",
                "disclosure": "No signer IDs (4 contributors): split by recording, so a contributor can appear in train and test; NOT signer-independent. Each recording also exists as left/right tilted copies (dataset augmentation): kept in train only."})
    Path(a.out, "isl60_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    print(json.dumps({k: rep[k] for k in ("clips", "words", "split", "excluded_sample_videos", "dropped_few_hand_frames", "outside_video_dataset")}))
    print("shared with INCLUDE:", rep["words_shared_with_include"])
    print("new words:", rep["new_words"])
    return 0


if __name__ == "__main__":
    sys.exit(main())
