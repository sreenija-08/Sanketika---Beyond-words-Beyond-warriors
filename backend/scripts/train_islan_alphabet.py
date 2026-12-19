"""Train and honestly evaluate the ISL alphabet + digit (A-Z, 1-10) static classifier from ISLAN landmarks (Track A).

Input: islan_landmarks.npz from scripts/extract_islan_landmarks.py (6 signers; the signer is the folder name in ISLAN Multi-Signers, confirmed by the official CSV).
Preprocessing: both hands are rotated in the image plane so the mean wrist->middle-knuckle direction points up (app/utils/orientation.py; ISLAN photos have arbitrary
orientation and without this step a held-out signer with upright photos scored 2%), then the app's own LandmarkExtractor.normalize_two_hands makes the 128-D feature.
Evaluation: LEAVE-ONE-SIGNER-OUT over the 6 signers, so every score is for a person the model never saw (this one IS signer-independent, unlike the INCLUDE word model).
Candidates (RandomForest, RBF-SVM, MLP) are compared on the same folds; the best mean accuracy wins. Choosing among 3 candidates on the same 6 folds makes the winner's
number slightly optimistic; all candidates' numbers are reported. Training folds use mirror augmentation (left<->right hands) plus small rotation/jitter augmentation.
The deployed model is refit on all 6 signers; its expected accuracy for a new person is the leave-one-signer-out figure, not an in-sample number.
Saved bundle matches SklearnSignClassifier: {model, label_encoder, classes, feature_dim=128, preprocessing_version "...+upright", metrics}. Licence of data: CC BY 4.0.
"""
import argparse, json, math, os, sys
from collections import Counter
from pathlib import Path
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
PREPROCESSING = "2.0_two_hand_128+upright"
ASPECT = 4.0 / 3.0


def hands_to_dicts(a, p):
    return [[{"x": float(q[0]), "y": float(q[1]), "z": float(q[2])} for q in a[s]] if p[s] else None for s in (0, 1)]


def canonical_arrays(landmarks, present, img_hw):
    """Upright every image's hands (using its true aspect ratio). Returns (N,2,21,3) float32 in the canonical 4:3 frame."""
    from app.utils.orientation import upright_hands
    out = np.zeros_like(landmarks, dtype=np.float32)
    for i, (lm, pr, hw) in enumerate(zip(landmarks, present, img_hw)):
        l, r = hands_to_dicts(lm, pr)
        l, r = upright_hands(l, r, float(hw[1]) / float(hw[0]))
        for s, h in ((0, l), (1, r)):
            if h is not None:
                out[i, s] = np.asarray([[q["x"], q["y"], q["z"]] for q in h], np.float32)
    return out


def features(canon, present):
    from app.utils.landmark_extractor import LandmarkExtractor
    return np.stack([np.asarray(LandmarkExtractor.normalize_two_hands(*hands_to_dicts(lm, pr), include_presence_mask=True), np.float32) for lm, pr in zip(canon, present)])


def mirror(canon, present):
    """Mirror image: swap the left/right slots and negate x (a left-handed signer's photo of the same sign)."""
    m = canon[:, ::-1].copy(); m[..., 0] = -m[..., 0]
    return m, present[:, ::-1].copy()


def jitter_copies(canon, present, rng, copies, max_deg=12.0, sigma=0.004):
    """Small independent per-hand in-plane rotations about the wrist (isotropic space) plus landmark noise."""
    L, P, S = [], [], []
    for i, (lm, pr) in enumerate(zip(canon, present)):
        for _ in range(copies):
            new = lm.copy()
            for s in (0, 1):
                if pr[s]:
                    th = math.radians(rng.uniform(-max_deg, max_deg)); c, sn = math.cos(th), math.sin(th)
                    rel = new[s, :, :2] - new[s, 0, :2]; rx = rel[:, 0] * ASPECT
                    new[s, :, 0] = new[s, 0, 0] + (c * rx - sn * rel[:, 1]) / ASPECT
                    new[s, :, 1] = new[s, 0, 1] + (sn * rx + c * rel[:, 1])
                    new[s] += rng.normal(0, sigma, new[s].shape).astype(np.float32)
            L.append(new); P.append(pr); S.append(i)
    return np.stack(L), np.stack(P), np.asarray(S)


def build_training(canon, present, y, rng, copies):
    mc, mp = mirror(canon, present)
    bc, bp, by = np.concatenate([canon, mc]), np.concatenate([present, mp]), np.concatenate([y, y])
    jc, jp, src = jitter_copies(bc, bp, rng, copies)
    return features(np.concatenate([bc, jc]), np.concatenate([bp, jp])), np.concatenate([by, by[src]])


def candidates():
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.neural_network import MLPClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.svm import SVC
    return {
        "random_forest": lambda: RandomForestClassifier(n_estimators=300, random_state=0, n_jobs=-1, class_weight="balanced"),
        "rbf_svm": lambda: make_pipeline(StandardScaler(), SVC(C=10, gamma="scale", probability=True, random_state=0)),
        "mlp": lambda: make_pipeline(StandardScaler(), MLPClassifier(hidden_layer_sizes=(128, 64), max_iter=600, alpha=1e-3, random_state=0)),
    }


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--landmarks", default=r"E:\sanketika\data\islan\islan_landmarks.npz")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "models", "isl_alphabet_model.joblib"))
    ap.add_argument("--copies", type=int, default=3)
    a = ap.parse_args(argv)
    import warnings; warnings.filterwarnings("ignore")
    import joblib
    from sklearn.metrics import accuracy_score, f1_score
    from sklearn.preprocessing import LabelEncoder
    d = np.load(a.landmarks)
    keep = d["present"].any(1)
    y, signer = d["label"][keep], d["signer"][keep]
    canon = canonical_arrays(d["landmarks"][keep], d["present"][keep], d["img_hw"][keep]); pres = d["present"][keep]
    print("images", len(keep), "with hands", int(keep.sum()), "signers", dict(Counter(signer.tolist())), flush=True)
    le = LabelEncoder().fit(y); ye = le.transform(y); classes = list(le.classes_)
    X = features(canon, pres)
    signers = sorted(set(signer.tolist())); rng = np.random.default_rng(0)
    folds = {}
    for s in signers:
        te = signer == s; tr = ~te
        folds[s] = (te, *build_training(canon[tr], pres[tr], ye[tr], rng, a.copies))
    res, held_probs = {}, {}
    for name, make in candidates().items():
        accs, f1s, per, P = [], [], {}, {}
        for s in signers:
            te, Xtr, ytr = folds[s]
            clf = make().fit(Xtr, ytr); proba = clf.predict_proba(X[te]); pred = clf.classes_[proba.argmax(1)]
            accs.append(float(accuracy_score(ye[te], pred))); f1s.append(float(f1_score(ye[te], pred, average="macro", zero_division=0)))
            per[s] = {"n": int(te.sum()), "accuracy": round(accs[-1], 4)}; P[s] = (proba.max(1), pred == ye[te])
        res[name] = {"mean_accuracy": round(float(np.mean(accs)), 4), "std_accuracy": round(float(np.std(accs)), 4), "mean_macro_f1": round(float(np.mean(f1s)), 4), "per_held_out_signer": per}
        held_probs[name] = P
        print(name, res[name]["mean_accuracy"], "+/-", res[name]["std_accuracy"], {k: v["accuracy"] for k, v in per.items()}, flush=True)
    majority = float(np.mean([(ye[signer == s] == np.bincount(ye[signer != s]).argmax()).mean() for s in signers]))
    best = max(res, key=lambda k: res[k]["mean_accuracy"])
    conf = np.concatenate([held_probs[best][s][0] for s in signers]); ok = np.concatenate([held_probs[best][s][1] for s in signers])
    table = []
    for t in (0.0, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8):
        m = conf >= t; table.append({"threshold": t, "coverage": round(float(m.mean()), 3), "accuracy_of_accepted": round(float(ok[m].mean()), 3) if m.any() else None})
    good = [r["threshold"] for r in table if r["accuracy_of_accepted"] and r["accuracy_of_accepted"] >= 0.85 and r["coverage"] >= 0.15]
    rec = min(good) if good else 0.5
    print("confidence table", table, "recommended threshold", rec, flush=True)
    final = candidates()[best]().fit(*build_training(canon, pres, ye, rng, a.copies))
    metrics = {"dataset": "ISLAN Multi-Signers (CC BY 4.0), static images, MediaPipe two-hand landmarks", "protocol": "leave-one-signer-out over 6 signers (signer-independent)", "images_used": int(keep.sum()),
               "classes": classes, "n_classes": len(classes), "images_per_class_min_max": [int(min(Counter(y.tolist()).values())), int(max(Counter(y.tolist()).values()))], "majority_baseline_accuracy": round(majority, 4),
               "preprocessing": "in-plane orientation normalisation (wrist->middle knuckle up) + app normalize_two_hands; mirror + rotation/jitter augmentation on training folds only",
               "candidates": res, "chosen": best, "confidence_vs_accuracy_leave_one_signer_out": table, "recommended_confidence_threshold": rec,
               "caveats": ["Only 6 signers and about 10 images per class: expect lower accuracy on new people, lighting and backgrounds than these studio-style photos.",
                           "The photos are static; J and Z are motion signs and only their snapshot images are used.", "Choosing among 3 candidates on the same 6 folds makes the winner's score slightly optimistic.",
                           "Single-handed and double-handed variants of a letter share one label.", "Not yet validated on live webcam frames; the live hand-slot (left/right) convention is assumed to match the photos."],
               "preprocessing_version": PREPROCESSING}
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "label_encoder": le, "classes": classes, "feature_dim": 128, "preprocessing_version": PREPROCESSING, "metrics": metrics}, out)
    out.with_name(out.stem + "_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("saved", out, "chosen", best, "LOSO accuracy", res[best]["mean_accuracy"], "majority", round(majority, 4), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
