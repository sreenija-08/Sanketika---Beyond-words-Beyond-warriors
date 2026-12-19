"""Train and honestly evaluate an ISL word classifier from the Stage 3A-4 landmark file (INCLUDE pilot: Colours + Seasons).

Inputs (all produced by the verified Kaggle run, numbers only):
  --landmarks  landmarks.npz   (clips, 32, 2 hands, 21, 3) + presence + valid_len + clip_id
  --index      landmarks_index.json
  --records    include_pilot_records.jsonl (labels, official split, quarantine status)
Method: only records marked `clean` (not cross-split / conflicting-label) with an official split are used. Features are the app's own
128-D two-hand normalisation (LandmarkExtractor.normalize_two_hands) resampled to 30 frames, plus 126 velocity deltas (254-D) - identical to what
the live sequence endpoint feeds the model. Candidates: majority baseline, RandomForest on clip statistics, BiGRU+attention. The model is chosen on the
official VALIDATION split; the TEST split is scored once, at the end, for every candidate.
Disclosure written into the metrics: INCLUDE has no signer IDs, so the official split is NOT signer-independent (the same signers/scenes may appear in
train and test), so the numbers are optimistic for new people. Never describe them as signer-independent.
"""
import argparse, json, os, re, sys
from collections import Counter
from pathlib import Path

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")

SEQ_LEN = 30


def clean_label(raw: str) -> str:
    return re.sub(r"^\s*\d+\.\s*", "", raw).strip()


def load_records(path):
    recs = {}
    for line in open(path, encoding="utf-8"):
        r = json.loads(line)
        recs[r["original_path"]] = r
    return recs


def spatial_128(lm, present, valid_len, normalise):
    """(32,2,21,3) normalised image coords -> (valid_len,128) app features. Frames with no hand are kept as zeros (mask 0)."""
    rows = []
    for t in range(int(valid_len)):
        hands = []
        for s in (0, 1):
            if present[t, s]:
                hands.append([{"x": float(p[0]), "y": float(p[1]), "z": float(p[2])} for p in lm[t, s]])
            else:
                hands.append(None)
        rows.append(np.asarray(normalise(hands[0], hands[1], include_presence_mask=True), np.float32))
    return np.stack(rows) if rows else np.zeros((0, 128), np.float32)


def resample(seq, n=SEQ_LEN):
    if len(seq) == 0:
        return np.zeros((n, 128), np.float32)
    idx = np.linspace(0, len(seq) - 1, n).round().astype(int)
    return seq[idx].astype(np.float32)


def build_dataset(landmarks_path, index_path, records_path):
    from app.ml.temporal_model import compute_temporal_feature_sequence
    from app.utils.landmark_extractor import LandmarkExtractor
    d = np.load(landmarks_path)
    idx = json.loads(Path(index_path).read_text(encoding="utf-8"))["clips"]
    recs = load_records(records_path)
    ids = [str(x) for x in d["clip_id"]]
    assert len(ids) == len(idx) == d["landmarks"].shape[0], "index and array lengths differ"
    X, y, split, meta, skipped, raws = [], [], [], [], Counter(), []
    for i, cid in enumerate(ids):
        member = cid.split("::", 1)[1]
        r = recs.get(member)
        if r is None:
            skipped["no_record_for_member"] += 1
            continue
        if r["status"] != "clean" or r["official_split"] not in ("train", "val", "test"):
            skipped["quarantined_or_no_split"] += 1
            continue
        if idx[i]["status"].startswith(("DECODE_FAILED", "EXCEPTION", "SKIPPED")):
            skipped["extraction_failed"] += 1
            continue
        s = spatial_128(d["landmarks"][i], d["present"][i], d["valid_len"][i], LandmarkExtractor.normalize_two_hands)
        frames_with_hand = float((s[:, 126] + s[:, 127] > 0).mean()) if len(s) else 0.0
        raws.append(s)
        X.append(compute_temporal_feature_sequence(resample(s)))
        y.append(clean_label(r["label"]))
        split.append(r["official_split"])
        meta.append({"clip": cid, "hand_frame_ratio": round(frames_with_hand, 3)})
    return (np.stack(X) if X else np.zeros((0, SEQ_LEN, 254), np.float32)), np.array(y), np.array(split), meta, dict(skipped), raws


def clip_stats(X):
    """Fixed-length features for the classic baseline: mean/std/min/max over time of the 254-D sequence."""
    return np.concatenate([X.mean(1), X.std(1), X.min(1), X.max(1)], axis=1)


def metrics_for(y_true, y_pred, classes):
    from sklearn.metrics import accuracy_score, precision_recall_fscore_support
    acc = float(accuracy_score(y_true, y_pred))
    p, r, f1, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    return {"accuracy": round(acc, 4), "macro_precision": round(float(p), 4), "macro_recall": round(float(r), 4), "macro_f1": round(float(f1), 4), "n": int(len(y_true))}


def window_features(raw, k):
    """The live buffer's view after k frames of a clip: the last (up to) 30 frames, turned into 254-D features exactly as sequence_service does."""
    from app.ml.temporal_model import compute_temporal_feature_sequence
    k = max(1, min(int(k), len(raw)))
    return compute_temporal_feature_sequence(raw[max(0, k - SEQ_LEN):k])


def batch_windows(raws, idxs, k):
    k = min([k] + [len(raws[i]) for i in idxs])
    return np.stack([window_features(raws[i], k) for i in idxs]).astype(np.float32)


def eval_windows(net, raws, y, ks=(10, 20, 32)):
    """Accuracy of the network when it only sees the first k frames of each clip (k=32 means the whole clip)."""
    import torch
    out = {}
    idx = list(range(len(raws)))
    with torch.no_grad():
        for k in ks:
            if not idx:
                out[str(k)] = None; continue
            pred = net(torch.from_numpy(batch_windows(raws, idx, k))).argmax(1).numpy()
            out[str(k)] = round(float((pred == y).mean()), 4)
    return out


def train_gru_windows(raws_tr, ytr, raws_va, yva, n_classes, epochs=100, seed=0):
    """BiGRU trained on live-style windows (random prefix length 5..32, 30% whole clips), selected on mean validation accuracy over k=10/20/32."""
    import torch, torch.nn as nn
    from app.ml.temporal_model import ISLTemporalGRU
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    net = ISLTemporalGRU(num_classes=n_classes)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.05)
    best, best_state, hist = -1.0, None, []
    n = len(raws_tr)
    for ep in range(1, epochs + 1):
        net.train(); perm = rng.permutation(n); tot = 0.0
        for s in range(0, n, 16):
            idxs = perm[s:s + 16].tolist()
            k = 32 if rng.random() < 0.3 else int(rng.integers(5, 33))
            bx = batch_windows(raws_tr, idxs, k)
            bx = bx + rng.normal(0, 0.01, bx.shape).astype(np.float32) * (np.abs(bx) > 0)
            by = torch.from_numpy(ytr[idxs]).long()
            opt.zero_grad(); loss = lossf(net(torch.from_numpy(bx)), by); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 2.0); opt.step(); tot += float(loss.detach()) * len(idxs)
        sched.step(); net.eval()
        w = eval_windows(net, raws_va, yva) if len(raws_va) else {"10": 0, "20": 0, "32": 0}
        score = float(np.mean([v for v in w.values() if v is not None])) if len(raws_va) else 0.0
        hist.append((ep, round(tot / n, 4), round(score, 4)))
        if score > best:
            best, best_state = score, {k_: v.clone() for k_, v in net.state_dict().items()}
    net.load_state_dict(best_state); net.eval()
    return net, best, hist


def train_gru(Xtr, ytr, Xva, yva, n_classes, epochs=80, seed=0):
    import torch, torch.nn as nn
    from torch.utils.data import DataLoader, TensorDataset
    from app.ml.temporal_model import ISLTemporalGRU
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    net = ISLTemporalGRU(num_classes=n_classes)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.05)
    best, best_state, hist = -1.0, None, []
    for ep in range(1, epochs + 1):
        net.train()
        Xa = Xtr + rng.normal(0, 0.01, Xtr.shape).astype(np.float32) * (np.abs(Xtr) > 0)     # small landmark jitter on present dims only
        dl = DataLoader(TensorDataset(torch.from_numpy(Xa), torch.from_numpy(ytr).long()), batch_size=16, shuffle=True)
        tot = 0.0
        for bx, by in dl:
            opt.zero_grad(); loss = lossf(net(bx), by); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 2.0); opt.step(); tot += float(loss) * len(bx)
        sched.step()
        net.eval()
        with torch.no_grad():
            va = float((net(torch.from_numpy(Xva)).argmax(1).numpy() == yva).mean()) if len(Xva) else 0.0
        hist.append((ep, round(tot / len(Xtr), 4), round(va, 4)))
        if va > best:
            best, best_state = va, {k: v.clone() for k, v in net.state_dict().items()}
    net.load_state_dict(best_state); net.eval()
    return net, best, hist


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--landmarks", required=True); ap.add_argument("--index", required=True); ap.add_argument("--records", required=True)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "models", "isl_include_gru.pt")); ap.add_argument("--epochs", type=int, default=80)
    ap.add_argument("--min-train-per-class", type=int, default=3)
    ap.add_argument("--dataset-name", default="INCLUDE pilot (Colours + Seasons), Stage 3A-4 MediaPipe landmarks")
    a = ap.parse_args(argv)
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import LabelEncoder
    X, y, split, meta, skipped, raws = build_dataset(a.landmarks, a.index, a.records)
    print("clips used:", len(y), "skipped:", skipped)
    tr, va, te = split == "train", split == "val", split == "test"
    counts = {s: dict(Counter(y[m].tolist())) for s, m in (("train", tr), ("val", va), ("test", te))}
    print({k: sum(v.values()) for k, v in counts.items()})
    keep = {c for c, n in counts["train"].items() if n >= a.min_train_per_class}
    dropped = sorted(set(y.tolist()) - keep)
    if dropped:
        print("classes dropped (too few train clips):", dropped)
        m = np.isin(y, list(keep)); X, y, split = X[m], y[m], split[m]; raws = [r for r, mm in zip(raws, m) if mm]; tr, va, te = split == "train", split == "val", split == "test"
    le = LabelEncoder().fit(y); classes = list(le.classes_); ye = le.transform(y)
    if len(classes) < 2 or tr.sum() < 10 or te.sum() < 5:
        print("BLOCKED: not enough clean clips to train/evaluate honestly"); return 2
    res = {"majority_baseline": metrics_for(ye[te], np.full(te.sum(), np.bincount(ye[tr]).argmax()), classes)}
    S = clip_stats(X)
    rf = RandomForestClassifier(n_estimators=400, random_state=0, n_jobs=-1, class_weight="balanced").fit(S[tr], ye[tr])
    res["random_forest"] = {"val": metrics_for(ye[va], rf.predict(S[va]), classes) if va.any() else None, "test": metrics_for(ye[te], rf.predict(S[te]), classes)}
    import torch
    sel = lambda m_: [r for r, f in zip(raws, m_) if f]
    net, best_val, hist = train_gru_windows(sel(tr), ye[tr], sel(va), ye[va], len(classes), a.epochs)
    with torch.no_grad():
        pv = net(torch.from_numpy(X[va])).argmax(1).numpy() if va.any() else np.array([], int); pt = net(torch.from_numpy(X[te])).argmax(1).numpy()
    res["bigru_attention"] = {"val": metrics_for(ye[va], pv, classes) if va.any() else None, "test": metrics_for(ye[te], pt, classes), "best_val_window_score": round(best_val, 4),
                              "test_accuracy_by_visible_frames": eval_windows(net, sel(te), ye[te]), "val_accuracy_by_visible_frames": eval_windows(net, sel(va), ye[va]),
                              "training": "live-style windows: random prefix of 5..32 frames (30% whole clips), same 254-D features as sequence_service"}
    chosen = "bigru_attention" if (res["bigru_attention"]["val"] or {"accuracy": 0})["accuracy"] >= (res["random_forest"]["val"] or {"accuracy": 0})["accuracy"] else "random_forest"
    from sklearn.metrics import confusion_matrix
    final_pred = pt if chosen == "bigru_attention" else rf.predict(S[te])
    per_class = {}
    for i, c in enumerate(classes):
        m = ye[te] == i
        per_class[c] = {"test_clips": int(m.sum()), "correct": int((final_pred[m] == i).sum())}
    out = {"dataset": a.dataset_name, "classes": classes, "clips_used": int(len(y)), "skipped": skipped, "dropped_classes": dropped,
           "split_counts": {s: int(m.sum()) for s, m in (("train", tr), ("val", va), ("test", te))}, "class_counts_per_split": counts, "results": res, "chosen_on_validation": chosen,
           "per_class_test": per_class, "confusion_matrix_test": confusion_matrix(ye[te], final_pred, labels=list(range(len(classes)))).tolist(), "seq_len": SEQ_LEN,
           "mean_hand_frame_ratio": round(float(np.mean([m["hand_frame_ratio"] for m in meta])), 3),
           "disclosure": "INCLUDE has no signer IDs. The official train/val/test split is NOT signer-independent: the same signers, clothing and backgrounds can appear in train and test, "
                         "so these numbers are optimistic for unseen people. Vocabulary is limited to the classes listed here. Do not describe this as signer-independent."}
    outp = Path(a.out); outp.parent.mkdir(parents=True, exist_ok=True)
    mp = outp.with_name(outp.stem + "_metrics.json"); mp.write_text(json.dumps(out, indent=2), encoding="utf-8")
    if True:
        torch.save({"model_state_dict": net.state_dict(), "classes": classes, "input_dim": 254, "hidden_dim": 128, "num_layers": 2, "arch": "gru", "metrics": {k: v for k, v in out.items() if k != "confusion_matrix_test"}}, outp)
        print("saved model:", outp)
    print(json.dumps({"chosen": chosen, "majority": res["majority_baseline"]["accuracy"], "rf_test": res["random_forest"]["test"]["accuracy"], "gru_test": res["bigru_attention"]["test"]["accuracy"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
