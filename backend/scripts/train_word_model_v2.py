"""Word model v2: trained for the live "segment" decision (one whole sign), with webcam-like augmentation, optionally with MOTION features.

    python -I scripts/train_word_model_v2.py --arm v2 --out models/isl_word_v2.pt        # shape + motion (262-D)
    python -I scripts/train_word_model_v2.py --arm v1 --out models/isl_word_v1aug.pt     # shape only (254-D), same training -> fair comparison

Augmentation (train only): half frame rate (browser ~6.5/s), start/end of the sign cut by up to 15% (hands-down boundary errors), short one-hand dropouts,
rotation +-8 deg, aspect/scale +-8%, landmark noise. Model chosen on VAL whole clips; TEST reported once: whole clip and at half frame rate.
INCLUDE has no signer IDs: NOT signer-independent.
"""
import argparse, json, os, sys, time
from collections import Counter
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
from app.ml.motion_features import FEATURE_VERSION, V2_INPUT_DIM, augment_clip, clip_features_v2  # noqa: E402


def load(a):
    from scripts.train_include_landmarks import clean_label, load_records
    d = np.load(a.landmarks); idx = json.loads(Path(a.index).read_text(encoding="utf-8"))["clips"]; recs = load_records(a.records)
    LM, PR, VL = d["landmarks"], d["present"], d["valid_len"]          # read each array ONCE (indexing an npz member re-reads the whole array)
    L, P, A, y, split = [], [], [], [], []
    for i, cid in enumerate(str(x) for x in d["clip_id"]):
        r = recs.get(cid.split("::", 1)[1])
        if not r or r["status"] != "clean" or r["official_split"] not in ("train", "val", "test"):
            continue
        if idx[i]["status"].startswith(("DECODE_FAILED", "EXCEPTION", "SKIPPED")):
            continue
        vl = int(VL[i])
        if vl < 2:
            continue
        L.append(LM[i][:vl].astype(np.float32)); P.append(PR[i][:vl].astype(np.float32))
        A.append((idx[i].get("width") or 1920) / float(idx[i].get("height") or 1080)); y.append(clean_label(r["label"])); split.append(r["official_split"])
    return L, P, np.array(A), np.array(y), np.array(split)


def augment(lm, pr, aspect, rng):
    return augment_clip(lm, pr, aspect, rng)


def feats(lm, pr, aspect, arm):
    f = clip_features_v2(lm, pr, aspect)
    return f if arm == "v2" else f[:, :254]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--arm", choices=["v1", "v2"], required=True); ap.add_argument("--out", required=True); ap.add_argument("--epochs", type=int, default=90)
    ap.add_argument("--landmarks", default=r"E:\sanketika\data\include_full\landmarks.npz"); ap.add_argument("--index", default=r"E:\sanketika\data\include_full\landmarks_index.json")
    ap.add_argument("--records", default=r"E:\sanketika\data\include_full\include_full_records.jsonl"); ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--extra", default="", help="extra landmark file from scripts/merge_isl60.py (landmarks, present, valid_len, label, split, aspect)")
    a = ap.parse_args(argv)
    import torch, torch.nn as nn
    from app.ml.temporal_model import ISLTemporalGRU
    torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed); torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    t0 = time.time()
    L, P, A, y, split = load(a)
    src = np.array(["include"] * len(y), dtype=object)
    if a.extra:
        z = np.load(a.extra); XL, XP, XV = z["landmarks"], z["present"], z["valid_len"]
        L += [XL[i][: int(XV[i])].astype(np.float32) for i in range(len(XV))]
        P += [XP[i][: int(XV[i])].astype(np.float32) for i in range(len(XV))]
        A = np.concatenate([A, z["aspect"].astype(float)]); y = np.concatenate([y, z["label"].astype(str)]); split = np.concatenate([split, z["split"].astype(str)])
        src = np.concatenate([src, np.array(["extra"] * len(XV), dtype=object)])
        print(f"extra data: {len(XV)} clips, {len(set(z['label'].tolist()))} words from {a.extra}", flush=True)
    tr_counts = Counter(y[split == "train"].tolist())
    keep = np.array([tr_counts[w] >= 3 for w in y])
    L = [l for l, k in zip(L, keep) if k]; P = [p for p, k in zip(P, keep) if k]; A, y, split, src = A[keep], y[keep], split[keep], src[keep]
    classes = sorted(set(y.tolist())); ci = {c: i for i, c in enumerate(classes)}; Y = np.array([ci[w] for w in y])
    tr, va, te = [np.nonzero(split == s)[0] for s in ("train", "val", "test")]
    dim = V2_INPUT_DIM if a.arm == "v2" else 254
    print(f"arm {a.arm} dim {dim} classes {len(classes)} train {len(tr)} val {len(va)} test {len(te)}", flush=True)

    def fixed(ids, half=False):
        out = []
        for i in ids:
            lm, pr = (L[i][::2], P[i][::2]) if half else (L[i], P[i])
            out.append(feats(lm, pr, A[i], a.arm))
        return torch.from_numpy(np.stack(out))
    Xva, Xte, Xte_half = fixed(va), fixed(te), fixed(te, half=True)
    net = ISLTemporalGRU(num_classes=len(classes), input_dim=dim)
    opt = torch.optim.AdamW(net.parameters(), lr=2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.1)
    best, best_state, hist = -1.0, None, []
    for ep in range(1, a.epochs + 1):
        net.train(); perm = rng.permutation(tr); tot = 0.0
        for s in range(0, len(perm), 32):
            ids = perm[s:s + 32]
            bx = torch.from_numpy(np.stack([feats(*augment(L[i], P[i], A[i], rng), a.arm) for i in ids]))
            by = torch.from_numpy(Y[ids]).long()
            opt.zero_grad(); loss = lossf(net(bx), by); loss.backward(); nn.utils.clip_grad_norm_(net.parameters(), 2.0); opt.step(); tot += float(loss.detach()) * len(ids)
        sched.step(); net.eval()
        with torch.no_grad():
            acc = float((net(Xva).argmax(1).numpy() == Y[va]).mean())
        hist.append((ep, round(tot / len(tr), 4), round(acc, 4)))
        if acc > best:
            best, best_state = acc, {k: v.clone() for k, v in net.state_dict().items()}
        if ep % 10 == 0:
            print(f"epoch {ep} loss {tot / len(tr):.3f} val {acc:.4f} best {best:.4f} ({time.time() - t0:.0f}s)", flush=True)
    net.load_state_dict(best_state); net.eval()
    with torch.no_grad():
        pv = torch.softmax(net(Xva), 1).numpy(); pt = torch.softmax(net(Xte), 1).numpy(); ph = torch.softmax(net(Xte_half), 1).numpy()
    top = lambda p, ids, k: float(np.mean([Y[i] in np.argsort(-q)[:k] for q, i in zip(p, ids)]))
    res = {"val_top1": round(top(pv, va, 1), 4), "test_top1": round(top(pt, te, 1), 4), "test_top3": round(top(pt, te, 3), 4),
           "test_half_rate_top1": round(top(ph, te, 1), 4), "test_half_rate_top3": round(top(ph, te, 3), 4)}
    for s_name in ("include", "extra"):
        m = src[te] == s_name
        if m.any():
            res[f"test_top1_{s_name}"] = round(float((pt.argmax(1)[m] == Y[te][m]).mean()), 4)
            res[f"test_n_{s_name}"] = int(m.sum())
    conf = {}
    for t in (0.4, 0.5, 0.6, 0.7):
        for name, p, ids in (("val", pv, va), ("test", pt, te)):
            m = p.max(1) >= t; ok = p.argmax(1) == Y[ids]
            conf[f"{name}@{t}"] = {"shown_%": round(100 * m.mean(), 1), "correct_%": round(100 * (ok & m).mean(), 1), "wrong_%": round(100 * (~ok & m).mean(), 1)}
    per = {c: {"test": int((Y[te] == i).sum()), "correct": int(((pt.argmax(1) == i) & (Y[te] == i)).sum())} for i, c in enumerate(classes)}
    out = {"arm": a.arm, "features": FEATURE_VERSION if a.arm == "v2" else "v1_shape", "input_dim": dim, "classes": classes, "results": res, "threshold_table": conf,
           "per_class_test": per, "history": hist, "elapsed_s": round(time.time() - t0),
           "training": "whole-sign (segment) training with webcam-like augmentation: half frame rate, boundary cuts <=15%, one-hand dropouts, rotation +-8deg, scale/aspect +-8%, noise",
           "disclosure": "INCLUDE has no signer IDs; split is NOT signer-independent. Hands only (no face/body)."}
    Path(a.out).with_name(Path(a.out).stem + "_metrics.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    torch.save({"model_state_dict": net.state_dict(), "classes": classes, "input_dim": dim, "hidden_dim": 128, "num_layers": 2, "arch": "gru",
                "features": out["features"], "metrics": {k: v for k, v in out.items() if k not in ("history", "per_class_test")}}, a.out)
    print("RESULT", json.dumps({"arm": a.arm, **res, "elapsed_s": out["elapsed_s"]}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
