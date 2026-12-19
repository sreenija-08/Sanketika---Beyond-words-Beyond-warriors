"""Sentence model v2: closed-set recognition of the 98 ISL-CSLTR sentences (it can only output one of them), for the live "segment" decision.

Differences from scripts/train_sentence_model.py (v1, 25.1% 4-fold):
  * shape + MOTION features (app/ml/motion_features.py, same as the live word model), with each video's real aspect ratio (16:9 or 3:4);
  * trained at webcam-like frame rates: the 25 fps videos are subsampled with a random stride 1-4 (the browser sends ~6.5 frames/s = stride ~4),
    no-hand frames at the ends are trimmed (the live segment starts when hands appear), plus augment_clip (cuts, dropouts, rotation, scale, noise);
  * arm "pretrained": the GRU starts from the deployed 262-word model (models/isl_word_v2.pt; INCLUDE, 3.8k clips), only the last layer is new.
Evaluation: stratified 4-fold over videos (each video scored once by a model that never saw it), at full rate and at BROWSER rate (stride 4).
NOT signer-independent: ISL-CSLTR does not publish which of its 7 signers made each video.
"""
import argparse, json, os, re, sys, time
from collections import Counter
from pathlib import Path
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.abspath(os.path.join(HERE, "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
from app.ml.motion_features import FEATURE_VERSION, V2_INPUT_DIM, augment_clip, clip_features_v2  # noqa: E402

T_OUT = 48
BROWSER_STRIDE = 4


def norm_sentence(s):
    return " ".join(re.sub(r"[^a-z ]", "", s.lower().replace("'", "")).split())


def trim(lm, pr):
    h = np.flatnonzero(pr.any(1))
    return (lm[h[0]:h[-1] + 1], pr[h[0]:h[-1] + 1]) if len(h) else (lm, pr)


def load(root):
    d = np.load(os.path.join(root, "isl_csltr_landmarks.npz"))
    lab = json.load(open(os.path.join(root, "isl_csltr_labels.json"), encoding="utf-8"))["videos"]
    asp = json.load(open(os.path.join(root, "isl_csltr_aspect.json"), encoding="utf-8"))
    LM, PR, VL, SF = d["landmarks"], d["present"], d["valid_len"], [str(x) for x in d["source_file"]]
    assert SF == asp["source_file"] and all(a == b["source_file"] for a, b in zip(SF, lab))
    L, P = [], []
    for i in range(len(SF)):
        lm, pr = trim(LM[i][: int(VL[i])].astype(np.float32), PR[i][: int(VL[i])].astype(np.float32))
        L.append(lm); P.append(pr)
    return L, P, np.array(asp["aspect"], dtype=np.float32), [norm_sentence(v["sentence"]) for v in lab], [v["sentence"] for v in lab]


def browser(lm, pr):
    return lm[::BROWSER_STRIDE], pr[::BROWSER_STRIDE]


def aug(lm, pr, a, rng):
    s = int(rng.choice([1, 2, 3, 4, 4, 5], p=[0.1, 0.2, 0.2, 0.2, 0.2, 0.1]))
    off = int(rng.integers(0, s))
    lm, pr = lm[off::s], pr[off::s]
    return augment_clip(lm, pr, a, rng)


def feats(lm, pr, a):
    return clip_features_v2(lm, pr, a, out_len=T_OUT)


def make_net(n_classes, pretrained):
    import torch
    from app.ml.temporal_model import ISLTemporalGRU
    net = ISLTemporalGRU(num_classes=n_classes, input_dim=V2_INPUT_DIM)
    if pretrained:
        sd = torch.load(pretrained, map_location="cpu", weights_only=False)["model_state_dict"]
        own = net.state_dict()
        net.load_state_dict({k: v for k, v in sd.items() if k in own and own[k].shape == v.shape}, strict=False)
    return net


def train(L, P, A, Y, ids, n_classes, epochs, seed, pretrained=None):
    import torch, torch.nn as nn
    torch.manual_seed(seed); rng = np.random.default_rng(seed)
    net = make_net(n_classes, pretrained)
    opt = torch.optim.AdamW(net.parameters(), lr=1e-3 if pretrained else 2e-3, weight_decay=1e-3)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=epochs)
    lossf = nn.CrossEntropyLoss(label_smoothing=0.1)
    ids = np.asarray(ids)
    for _ in range(epochs):
        net.train()
        for b in np.array_split(rng.permutation(ids), max(1, len(ids) // 24)):
            x = torch.from_numpy(np.stack([feats(*aug(L[i], P[i], A[i], rng)) for i in b]))
            opt.zero_grad(); loss = lossf(net(x), torch.from_numpy(Y[b]).long()); loss.backward()
            nn.utils.clip_grad_norm_(net.parameters(), 2.0); opt.step()
        sched.step()
    net.eval()
    return net


def predict(net, L, P, A, ids, rate):
    import torch
    xs = [feats(*(browser(L[i], P[i]) if rate == "browser" else (L[i], P[i])), A[i]) for i in ids]
    with torch.no_grad():
        return torch.softmax(net(torch.from_numpy(np.stack(xs))), 1).numpy()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=r"E:\sanketika\data\isl_csltr"); ap.add_argument("--epochs", type=int, default=80)
    ap.add_argument("--word-model", default=os.path.join(HERE, "..", "models", "isl_word_v2.pt"))
    ap.add_argument("--arms", default="scratch,pretrained"); ap.add_argument("--folds", type=int, default=4); ap.add_argument("--min-videos", type=int, default=4)
    ap.add_argument("--final-arm", default="auto"); ap.add_argument("--out", default=os.path.join(HERE, "..", "models", "isl_sentence_v2.pt"))
    a = ap.parse_args(argv)
    import torch
    from sklearn.model_selection import StratifiedKFold
    torch.set_num_threads(max(1, (os.cpu_count() or 4) // 2))
    t0 = time.time()
    L, P, A, y, raw = load(a.root)
    cnt = Counter(y); keep = np.flatnonzero([cnt[s] >= a.min_videos for s in y])
    classes = sorted({y[i] for i in keep}); ci = {c: i for i, c in enumerate(classes)}
    display = {}
    for i in keep:
        display.setdefault(y[i], raw[i].strip())
    Y = np.full(len(y), -1); Y[keep] = [ci[y[i]] for i in keep]
    print(f"sentences {len(classes)} videos {len(keep)} dropped {sorted(s for s in cnt if cnt[s] < a.min_videos)}", flush=True)
    arms = a.arms.split(",")
    probs = {arm: {r: np.zeros((len(y), len(classes)), np.float32) for r in ("full", "browser")} for arm in arms}
    skf = StratifiedKFold(n_splits=a.folds, shuffle=True, random_state=0)
    for f, (tr, te) in enumerate(skf.split(keep, Y[keep]), 1):
        tr, te = keep[tr], keep[te]
        for arm in arms:
            net = train(L, P, A, Y, tr, len(classes), a.epochs, seed=f, pretrained=a.word_model if arm == "pretrained" else None)
            for r in ("full", "browser"):
                probs[arm][r][te] = predict(net, L, P, A, te, r)
        print(f"fold {f} " + " ".join(f"{arm} browser {float((probs[arm]['browser'][te].argmax(1) == Y[te]).mean()):.3f}" for arm in arms) + f" ({time.time() - t0:.0f}s)", flush=True)
    res = {}
    for arm in arms:
        res[arm] = {}
        for r in ("full", "browser"):
            p = probs[arm][r][keep]; yy = Y[keep]; top = np.argsort(-p, 1)
            row = {"top1": round(float((top[:, 0] == yy).mean()), 4), "top3": round(float((top[:, :3] == yy[:, None]).any(1).mean()), 4),
                   "top5": round(float((top[:, :5] == yy[:, None]).any(1).mean()), 4)}
            for t in (0.3, 0.4, 0.5, 0.6, 0.7):
                m = p.max(1) >= t; ok = top[:, 0] == yy
                row[f"@{t}"] = {"shown_%": round(100 * m.mean(), 1), "correct_%": round(100 * (ok & m).mean(), 1), "wrong_%": round(100 * (~ok & m).mean(), 1)}
            res[arm][r] = row
        print("RESULT", arm, json.dumps(res[arm]), flush=True)
    final_arm = a.final_arm if a.final_arm != "auto" else max(arms, key=lambda k: res[k]["browser"]["top1"])
    p = probs[final_arm]["browser"][keep]
    per = {classes[c]: round(float((p.argmax(1)[Y[keep] == c] == c).mean()), 3) for c in range(len(classes))}
    net = train(L, P, A, Y, keep, len(classes), a.epochs, seed=7, pretrained=a.word_model if final_arm == "pretrained" else None)
    metrics = {"task": "closed-set sentence recognition (98 ISL-CSLTR sentences); output is always one of them", "features": FEATURE_VERSION, "T": T_OUT,
               "classes": classes, "display": display, "final_arm": final_arm, "evaluation_4fold": res, "per_sentence_browser_top1": per,
               "previous_v1_4fold_top1": 0.251, "chance": round(1 / len(classes), 4),
               "disclosure": ["NOT signer-independent: ISL-CSLTR has no per-video signer IDs.", "Fixed sentences only, signed as one unit.", "Not webcam-validated."],
               "elapsed_s": round(time.time() - t0)}
    out = Path(a.out)
    torch.save({"model_state_dict": net.state_dict(), "classes": classes, "display": display, "input_dim": V2_INPUT_DIM, "hidden_dim": 128, "num_layers": 2,
                "arch": "gru", "features": FEATURE_VERSION, "T": T_OUT, "metrics": {k: v for k, v in metrics.items() if k != "per_sentence_browser_top1"}}, out)
    out.with_name(out.stem + "_metrics.json").write_text(json.dumps(metrics, indent=1), encoding="utf-8")
    print("SAVED", out, final_arm, f"{time.time() - t0:.0f}s", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
