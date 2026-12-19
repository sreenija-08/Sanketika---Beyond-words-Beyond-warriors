"""Closed-set ISL SENTENCE recogniser from hand landmarks (ISL-CSLTR + ISLVT). It can only ever output one of the sentences it was trained on.

Data (numbers only, made by scripts/extract_sentence_video_landmarks.py, 96 frames per video):
  ISL-CSLTR (Mendeley kcmpdxky7p, CC BY 4.0): 101 sentence folders, 687 videos, 7 signers - but NO per-video signer ID is published.
  ISLVT (Mendeley 98mzk82wbb, CC BY 4.0): 78 sentences, ONE signer, one performance per sentence filmed from two camera views.
Features: the app's own 128-D two-hand normalisation per frame, resampled to T frames, then the same 254-D temporal features as the word model.
Evaluation (honest, and labelled):
  1. ISL-CSLTR, sentences with >= 4 videos, stratified 4-fold over VIDEOS: every video is scored once by a model that never saw it.
     NOT signer-independent (signer IDs are not published, so the same person's other video of a sentence can be in training).
  2. The same folds with every ISLVT video added to training (do 78 extra sentences hurt the ISL-CSLTR ones?).
  3. ISLVT cross-view: one camera view in training, the other in test. Same signer, same performance: an UPPER BOUND, not a real test.
Candidates: RandomForest on clip statistics and BiGRU+attention (app ISLTemporalGRU). The final model (chosen by test 1) is trained on all
ISL-CSLTR + ISLVT videos and saved to --out (a NEW file; nothing in the app is changed).
"""
import argparse, json, math, os, re, sys, time
from collections import Counter
from pathlib import Path
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
from train_include_landmarks import spatial_128  # noqa: E402


def norm_sentence(s):
    return " ".join(re.sub(r"[^a-z ]", "", s.lower().replace("'", "")).split())


def load(npz, labels_json, key):
    d = np.load(npz)
    lab = json.load(open(labels_json, encoding="utf-8"))["videos"]
    assert len(lab) == d["landmarks"].shape[0] and all(str(a) == b["source_file"] for a, b in zip(d["source_file"], lab))
    y = [norm_sentence(v[key]) for v in lab]
    return d["landmarks"], d["present"], d["valid_len"], y, lab


def spatial_all(lm, pr, vl, mirror=False):
    from app.utils.landmark_extractor import LandmarkExtractor
    out = []
    for a, p, v in zip(lm, pr, vl):
        if mirror:      # a left-handed signer's version of the same sentence: swap hands and flip x
            a = a[:, ::-1].copy(); a[..., 0] = 1.0 - a[..., 0]; p = p[:, ::-1].copy()
        out.append(spatial_128(a, p, v, LandmarkExtractor.normalize_two_hands))
    return out


def to_seq(s, T, rng=None):
    from app.ml.temporal_model import compute_temporal_feature_sequence
    n = len(s)
    if n == 0:
        return np.zeros((T, 254), np.float32)
    a, b = 0, n - 1
    if rng is not None and n > 8:        # timing augmentation: trim up to 8% at each end, then resample
        a = int(rng.integers(0, max(1, int(0.08 * n)))); b = n - 1 - int(rng.integers(0, max(1, int(0.08 * n))))
    idx = np.linspace(a, b, T).round().astype(int)
    return compute_temporal_feature_sequence(s[idx].astype(np.float32)).astype(np.float32)


def stats(X):
    return np.concatenate([X.mean(1), X.std(1), X.min(1), X.max(1)], axis=1)


def train_gru(seqs_tr, ytr, n_classes, T, epochs, seed=0, aug_copies=2):
    import torch, torch.nn as nn
    from app.ml.temporal_model import ISLTemporalGRU
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    net = ISLTemporalGRU(num_classes=n_classes)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.1)
    n = len(seqs_tr)
    for ep in range(epochs):
        net.train()
        X = np.stack([to_seq(s, T, rng) for s in seqs_tr]); X = X + rng.normal(0, 0.01, X.shape).astype(np.float32) * (np.abs(X) > 0)
        perm = rng.permutation(n)
        for st in range(0, n, 32):
            b = perm[st:st + 32]
            opt.zero_grad(); loss = lossf(net(torch.from_numpy(X[b])), torch.from_numpy(ytr[b]).long()); loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 2.0); opt.step()
        sched.step()
    net.eval()
    return net


def predict_gru(net, seqs, T):
    import torch
    with torch.no_grad():
        p = torch.softmax(net(torch.from_numpy(np.stack([to_seq(s, T) for s in seqs]))), 1).numpy()
    return p


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--csltr", default=r"E:\sanketika\data\isl_csltr"); ap.add_argument("--islvt", default=r"E:\sanketika\data\islvt")
    ap.add_argument("--T", type=int, default=64); ap.add_argument("--epochs", type=int, default=60); ap.add_argument("--folds", type=int, default=4)
    ap.add_argument("--min-videos", type=int, default=4)
    ap.add_argument("--final-only-csltr", action="store_true", help="skip evaluation; train the final model on ISL-CSLTR only (the better arm in the 4-fold test)")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "models", "isl_sentence_gru.pt"))
    a = ap.parse_args(argv)
    import warnings; warnings.filterwarnings("ignore")
    import torch
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.model_selection import StratifiedKFold
    t0 = time.time()
    lmA, prA, vlA, yA, labA = load(os.path.join(a.csltr, "isl_csltr_landmarks.npz"), os.path.join(a.csltr, "isl_csltr_labels.json"), "sentence")
    lmB, prB, vlB, yB, labB = load(os.path.join(a.islvt, "islvt_landmarks.npz"), os.path.join(a.islvt, "islvt_labels.json"), "english")
    cA = Counter(yA); keepA = np.asarray([cA[s] >= a.min_videos for s in yA])
    sA, sAm = spatial_all(lmA, prA, vlA), spatial_all(lmA, prA, vlA, mirror=True)
    sB, sBm = spatial_all(lmB, prB, vlB), spatial_all(lmB, prB, vlB, mirror=True)
    classes = sorted(set(np.asarray(yA)[keepA].tolist()) | set(yB)); ci = {c: i for i, c in enumerate(classes)}
    YA, YB = np.asarray([ci.get(s, -1) for s in yA]), np.asarray([ci[s] for s in yB])
    idxA = np.flatnonzero(keepA)
    print("ISL-CSLTR sentences used", len(set(np.asarray(yA)[keepA].tolist())), "videos", len(idxA), "| dropped (<%d videos)" % a.min_videos, sorted(s for s in cA if cA[s] < a.min_videos),
          "| ISLVT sentences", len(set(yB)), "videos", len(yB), "| total classes", len(classes), round(time.time() - t0), "s", flush=True)
    if a.final_only_csltr:
        cl2 = sorted(set(np.asarray(yA)[keepA].tolist())); c2 = {c: i for i, c in enumerate(cl2)}; Y2 = np.asarray([c2[yA[i]] for i in idxA])
        final = train_gru([sA[i] for i in idxA] + [sAm[i] for i in idxA], np.concatenate([Y2, Y2]), len(cl2), a.T, a.epochs, seed=7)
        prev = json.loads(Path(a.out).with_name(Path(a.out).stem + "_metrics.json").read_text(encoding="utf-8"))
        prev.update({"classes": cl2, "n_classes": len(cl2), "chance_accuracy": round(1 / len(cl2), 4), "final_model_training_data": "ISL-CSLTR only (98 sentences, 682 videos + mirrored copies); ISLVT left out because adding it lowered ISL-CSLTR accuracy (22.3% vs 25.1%) and its own cross-view score was 3%",
                     "evaluation_note": "evaluation_csltr_4fold.gru_csltr_only is the matching estimate for this model"})
        torch.save({"model_state_dict": final.state_dict(), "classes": cl2, "input_dim": 254, "hidden_dim": 128, "num_layers": 2, "arch": "gru", "T": a.T, "metrics": prev}, a.out)
        Path(a.out).with_name(Path(a.out).stem + "_metrics.json").write_text(json.dumps(prev, indent=2), encoding="utf-8")
        print("saved CSLTR-only final model", a.out, len(cl2), "classes", round(time.time() - t0), "s", flush=True)
        return 0
    skf = StratifiedKFold(n_splits=a.folds, shuffle=True, random_state=0)
    res = {k: {"correct": 0, "top5": 0, "n": 0} for k in ("rf_csltr_only", "gru_csltr_only", "gru_with_islvt")}
    conf_ok = []
    for f, (tr, te) in enumerate(skf.split(idxA, YA[idxA]), 1):
        tr, te = idxA[tr], idxA[te]
        Xtr = np.stack([to_seq(sA[i], a.T) for i in tr]); Xte = np.stack([to_seq(sA[i], a.T) for i in te])
        rf = RandomForestClassifier(n_estimators=500, random_state=0, n_jobs=-1, class_weight="balanced").fit(stats(Xtr), YA[tr])
        pr_rf = rf.predict_proba(stats(Xte)); top = rf.classes_[np.argsort(-pr_rf, 1)[:, :5]]
        res["rf_csltr_only"]["correct"] += int((top[:, 0] == YA[te]).sum()); res["rf_csltr_only"]["top5"] += int((top == YA[te][:, None]).any(1).sum()); res["rf_csltr_only"]["n"] += len(te)
        for arm, extra in (("gru_csltr_only", False), ("gru_with_islvt", True)):
            seqs = [sA[i] for i in tr] + [sAm[i] for i in tr]; ys = list(YA[tr]) * 2
            if extra:
                seqs += sB + sBm; ys += list(YB) * 2
            net = train_gru(seqs, np.asarray(ys), len(classes), a.T, a.epochs, seed=f)
            p = predict_gru(net, [sA[i] for i in te], a.T); top = np.argsort(-p, 1)[:, :5]
            res[arm]["correct"] += int((top[:, 0] == YA[te]).sum()); res[arm]["top5"] += int((top == YA[te][:, None]).any(1).sum()); res[arm]["n"] += len(te)
            if arm == "gru_csltr_only":
                conf_ok += list(zip(p.max(1).tolist(), (top[:, 0] == YA[te]).tolist()))
        print("fold", f, {k: (round(v["correct"] / max(v["n"], 1), 3), v["n"]) for k, v in res.items()}, round(time.time() - t0), "s", flush=True)
    summary = {k: {"accuracy": round(v["correct"] / v["n"], 4), "top5_accuracy": round(v["top5"] / v["n"], 4), "videos_scored": v["n"]} for k, v in res.items()}
    conf = np.asarray([c for c, _ in conf_ok]); ok = np.asarray([o for _, o in conf_ok])
    table = [{"threshold": t, "coverage": round(float((conf >= t).mean()), 3), "accuracy_of_accepted": round(float(ok[conf >= t].mean()), 3) if (conf >= t).any() else None} for t in (0.0, 0.3, 0.5, 0.7, 0.9)]
    # ISLVT cross-view upper bound
    v1 = np.asarray([v["view"] == "first_view" for v in labB]); has2 = Counter(yB)
    trB = [i for i in range(len(yB)) if v1[i] or has2[yB[i]] == 1]; teB = [i for i in range(len(yB)) if not v1[i] and has2[yB[i]] == 2]
    seqs = [sA[i] for i in idxA] + [sAm[i] for i in idxA] + [sB[i] for i in trB] + [sBm[i] for i in trB]; ys = list(YA[idxA]) * 2 + list(YB[trB]) * 2
    net = train_gru(seqs, np.asarray(ys), len(classes), a.T, a.epochs, seed=99)
    pB = predict_gru(net, [sB[i] for i in teB], a.T)
    cross = {"accuracy": round(float((pB.argmax(1) == YB[teB]).mean()), 4), "videos_scored": len(teB),
             "warning": "same signer, same performance, other camera angle: an upper bound, NOT evidence it works for other people"}
    print("ISLVT cross-view (upper bound only)", cross, flush=True)
    # final model on everything
    seqs = [sA[i] for i in idxA] + [sAm[i] for i in idxA] + sB + sBm; ys = list(YA[idxA]) * 2 + list(YB) * 2
    final = train_gru(seqs, np.asarray(ys), len(classes), a.T, a.epochs, seed=7)
    metrics = {"task": "closed-set sentence recognition: output is always one of the trained sentences", "classes": classes, "n_classes": len(classes), "T": a.T,
               "datasets": {"ISL-CSLTR": "Mendeley kcmpdxky7p, CC BY 4.0, 7 signers (no per-video signer IDs)", "ISLVT": "Mendeley 98mzk82wbb, CC BY 4.0, 1 signer, 2 camera views"},
               "csltr_sentences_used": len(set(np.asarray(yA)[keepA].tolist())), "csltr_dropped_sentences": sorted(s for s in cA if cA[s] < a.min_videos),
               "evaluation_csltr_4fold": summary, "chance_accuracy": round(1 / len(classes), 4), "confidence_table_gru_csltr_only": table, "islvt_cross_view_upper_bound": cross,
               "disclosure": ["NOT signer-independent: ISL-CSLTR does not say which of its 7 signers made each video, so a signer's other video of the same sentence can be in training.",
                              "ISLVT sentences have only one performance each, so they cannot be tested honestly; the cross-view number is an upper bound only.",
                              "It recognises only these fixed sentences, signed as whole units. It cannot translate a new sentence or a different word order.",
                              "Not validated on a live webcam."],
               "elapsed_s": round(time.time() - t0)}
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"model_state_dict": final.state_dict(), "classes": classes, "input_dim": 254, "hidden_dim": 128, "num_layers": 2, "arch": "gru", "T": a.T, "metrics": metrics}, out)
    out.with_name(out.stem + "_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps({"csltr_4fold": summary, "chance": metrics["chance_accuracy"], "confidence": table, "islvt_cross_view": cross["accuracy"]}), flush=True)
    print("saved", out, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
