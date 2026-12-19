"""Does adding the ISL Hand Gesture Dataset (Mendeley n34wm8sb3x, CC BY 4.0; ONE signer, one-handed letters, near-duplicate video frames) improve the letter model?

Honest test: leave-one-ISLAN-signer-out (6 folds). ISL Hand Gesture images are only ever TRAINING data, so every score is on a person the model never saw.
Arms, all with the deployed classifier (RBF-SVM, same preprocessing as scripts/train_islan_alphabet.py):
  A  ISLAN only (reproduces the current model's 74.2%)
  B  ISLAN + ISL Hand Gesture (capped per letter; tried at two caps)
  C  ISL Hand Gesture only, tested on ISLAN letters (cross-dataset; digits excluded because the dataset has none)
Scores are split into one-handed and two-handed ISLAN test images, because the new data only shows one-handed letters.
--save writes the best B model to --out and keeps a backup of the current model; nothing is written unless B beats A by at least 1 point overall
without losing more than 1 point on two-handed letters.
"""
import argparse, json, os, shutil, sys, time
from collections import Counter
from pathlib import Path
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.dirname(__file__))
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "3")
import train_islan_alphabet as T  # noqa: E402


def load_ihg(path, cap, seed=0):
    d = np.load(path)
    keep = d["present"].any(1)
    lab, lm, pr, hw, src = d["label"][keep], d["landmarks"][keep], d["present"][keep], d["img_hw"][keep], d["scale_used"][keep]
    rng = np.random.default_rng(seed); idx = []
    for l in sorted(set(lab.tolist())):
        ii = np.flatnonzero(lab == l)
        idx += sorted(rng.choice(ii, min(cap, len(ii)), replace=False).tolist()) if cap else ii.tolist()
    idx = np.asarray(idx)
    return T.canonical_arrays(lm[idx], pr[idx], hw[idx]), pr[idx], lab[idx], {"available_with_hand": int(keep.sum()), "used": int(len(idx)), "from_fallback": int((src[idx] == -2).sum())}


def svm():
    return T.candidates()["rbf_svm"]()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--islan", default=r"E:\sanketika\data\islan\islan_landmarks.npz")
    ap.add_argument("--ihg", default=r"E:\sanketika\data\isl_hand_gesture\isl_hand_gesture_landmarks.npz")
    ap.add_argument("--caps", default="40,120"); ap.add_argument("--copies", type=int, default=3)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "models", "isl_alphabet_model.joblib"))
    ap.add_argument("--report", default=os.path.join(os.path.dirname(__file__), "..", "models", "isl_alphabet_ihg_experiment.json"))
    ap.add_argument("--save", action="store_true")
    a = ap.parse_args(argv)
    import warnings; warnings.filterwarnings("ignore")
    import joblib
    from sklearn.preprocessing import LabelEncoder
    d = np.load(a.islan); keep = d["present"].any(1)
    y, signer, pres = d["label"][keep], d["signer"][keep], d["present"][keep]
    canon = T.canonical_arrays(d["landmarks"][keep], pres, d["img_hw"][keep])
    two = pres.all(1); letter = np.asarray([s.isalpha() for s in y])
    le = LabelEncoder().fit(y); ye = le.transform(y); X = T.features(canon, pres)
    signers = sorted(set(signer.tolist())); t0 = time.time()

    def score(pred, te):
        ok = pred == ye[te]
        return {"all": round(float(ok.mean()), 4), "one_handed": round(float(ok[~two[te]].mean()), 4), "two_handed": round(float(ok[two[te]].mean()), 4),
                "letters_only": round(float(ok[letter[te]].mean()), 4), "n": int(te.sum())}

    def run(extra=None, extra_copies=1, ihg_only=False):
        per, oks = {}, []
        rng = np.random.default_rng(0)
        for s in signers:
            te = signer == s; tr = ~te
            if ihg_only:
                Xtr, ytr = T.build_training(extra[0], extra[1], le.transform(extra[2]), rng, extra_copies)
                te = te & letter
            else:
                Xtr, ytr = T.build_training(canon[tr], pres[tr], ye[tr], rng, a.copies)
                if extra is not None:
                    Xe, yex = T.build_training(extra[0], extra[1], le.transform(extra[2]), rng, extra_copies)
                    Xtr, ytr = np.concatenate([Xtr, Xe]), np.concatenate([ytr, yex])
            pred = svm().fit(Xtr, ytr).predict(X[te])
            per[s] = score(pred, te); oks.append(per[s])
            print("   fold", s, per[s], round(time.time() - t0), "s", flush=True)
        mean = {k: round(float(np.mean([p[k] for p in oks])), 4) for k in ("all", "one_handed", "two_handed", "letters_only")}
        mean["std_all"] = round(float(np.std([p["all"] for p in oks])), 4)
        return {"mean": mean, "per_held_out_signer": per}

    rep = {"protocol": "leave-one-ISLAN-signer-out (6 folds); ISL Hand Gesture used only as training data", "islan_test_images": int(keep.sum()),
           "islan_two_handed_share": round(float(two.mean()), 3), "arms": {}}
    print("A: ISLAN only", flush=True)
    rep["arms"]["A_islan_only"] = run()
    best_cap = None
    for cap in [int(c) for c in a.caps.split(",")]:
        c2, p2, y2, info = load_ihg(a.ihg, cap)
        print(f"B: ISLAN + ISL Hand Gesture, cap {cap}/letter", info, flush=True)
        r = run((c2, p2, y2)); r["ihg"] = info
        rep["arms"][f"B_islan_plus_ihg_cap{cap}"] = r
        A = rep["arms"]["A_islan_only"]["mean"]
        better = r["mean"]["all"] >= A["all"] + 0.01 and r["mean"]["two_handed"] >= A["two_handed"] - 0.01     # a real gain, not noise, and no loss on two-handed letters
        if better and (best_cap is None or r["mean"]["all"] > rep["arms"][f"B_islan_plus_ihg_cap{best_cap}"]["mean"]["all"]):
            best_cap = cap
    c2, p2, y2, info = load_ihg(a.ihg, 120)
    print("C: ISL Hand Gesture only -> ISLAN letters", flush=True)
    r = run((c2, p2, y2), ihg_only=True); r["ihg"] = info; rep["arms"]["C_ihg_only_on_islan_letters"] = r
    rep["best_cap_beating_A"] = best_cap
    rep["caveats"] = ["ISL Hand Gesture has one signer and one background; its 550 images per letter are near-duplicate video frames.",
                      "About two thirds of its images gave no MediaPipe hand even with the lower-threshold fallback; only images with a hand are used.",
                      "Choosing the cap on the same 6 folds makes the B score slightly optimistic.", "Still not a live-webcam result."]
    Path(a.report).write_text(json.dumps(rep, indent=2), encoding="utf-8")
    print("SUMMARY", json.dumps({k: v["mean"] for k, v in rep["arms"].items()}), "best_cap", best_cap, flush=True)
    if a.save and best_cap:
        c2, p2, y2, info = load_ihg(a.ihg, best_cap)
        rng = np.random.default_rng(0)
        Xa, ya = T.build_training(canon, pres, ye, rng, a.copies); Xe, yex = T.build_training(c2, p2, le.transform(y2), rng, 1)
        final = svm().fit(np.concatenate([Xa, Xe]), np.concatenate([ya, yex]))
        out = Path(a.out); bak = out.with_name(out.stem + ".islan_only_backup.joblib")
        if out.exists() and not bak.exists():
            shutil.copy2(out, bak)
            if out.with_name(out.stem + "_metrics.json").exists():
                shutil.copy2(out.with_name(out.stem + "_metrics.json"), bak.with_name(bak.stem + "_metrics.json"))
        old = json.loads(out.with_name(out.stem + "_metrics.json").read_text(encoding="utf-8"))
        b = rep["arms"][f"B_islan_plus_ihg_cap{best_cap}"]
        metrics = dict(old)
        metrics.update({"dataset": "ISLAN Multi-Signers + ISL Hand Gesture (Mendeley n34wm8sb3x), both CC BY 4.0", "chosen": "rbf_svm",
                        "leave_one_signer_out_mean_accuracy": b["mean"]["all"], "leave_one_signer_out": b, "islan_only_same_protocol": rep["arms"]["A_islan_only"]["mean"],
                        "ihg_training_images": info, "caveats": old.get("caveats", []) + rep["caveats"]})
        joblib.dump({"model": final, "label_encoder": le, "classes": list(le.classes_), "feature_dim": 128, "preprocessing_version": T.PREPROCESSING, "metrics": metrics}, out)
        out.with_name(out.stem + "_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
        print("SAVED", out, "backup", bak, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
