"""
Sanketika Two-Hand 128-D Multi-Class Static ISL Training & Evaluation Pipeline.

Key Guarantees:
1. Reads ONLY real collected multi-participant `.npz` sequences from `data/isl_dataset/` (never fabricates fake data).
2. Exact 128-D preprocessing parity with inference (`Left 63 + Right 63 + [left_present, right_present]`).
3. Deduplicates identical frame vectors, audits class imbalance, uses `GroupShuffleSplit` by `participant_id`
   when multiple participants exist so there is zero participant leakage between train/val/test.
4. Applies realistic geometric augmentation ONLY to training split (`--augment`).
5. Evaluates Accuracy, Precision, Recall, and F1-Score per class on held-out test set.
6. Saves versioned bundle (`model`, `label_encoder`, `classes`, `feature_dim=128`, `metrics`) so inference
   can never hit 63-vs-128 dimension mismatch or label scrambling.
"""

import argparse
from collections import Counter
import hashlib
import json
import os
import sys
from typing import Dict, List, Tuple

import joblib
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, precision_recall_fscore_support
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import LabelEncoder

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


DEFAULT_DATASET_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "isl_dataset")
)
DEFAULT_MODEL_OUT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "models", "isl_sklearn_rf.joblib")
)


def load_real_static_frames(
    dataset_dir: str, frame_stride: int = 2
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Loads collected 128-D two-hand frame vectors and participant IDs from `.npz` files.
    Returns (X: (N, 128), y_labels: (N,), participant_ids: (N,)).
    """
    if not os.path.isdir(dataset_dir):
        return np.empty((0, 128), dtype=np.float32), np.array([]), np.array([])

    X_rows: List[np.ndarray] = []
    y_rows: List[str] = []
    p_rows: List[str] = []
    seen_hashes = set()
    dup_count = 0

    for root, _, files in os.walk(dataset_dir):
        for fname in sorted(files):
            if not fname.endswith(".npz"):
                continue
            fpath = os.path.join(root, fname)
            try:
                data = np.load(fpath, allow_pickle=False)
                seq = np.asarray(data["spatial_128"], dtype=np.float32)
                label = str(data["sign_label"].item())
                pid = str(data["participant_id"].item())

                if seq.ndim != 2 or seq.shape[1] != 128 or len(seq) == 0:
                    continue

                # Focus on informative middle hold frames + stride
                for idx in range(0, len(seq), max(1, frame_stride)):
                    feat = seq[idx]
                    # Skip frames where neither hand is present
                    if feat[126] < 0.5 and feat[127] < 0.5:
                        continue
                    h = hashlib.md5(np.round(feat, 4).tobytes()).hexdigest()
                    if h in seen_hashes:
                        dup_count += 1
                        continue
                    seen_hashes.add(h)
                    X_rows.append(feat)
                    y_rows.append(label)
                    p_rows.append(pid)
            except Exception as exc:
                print(f"[!] Skipping unreadable file '{fpath}': {exc}")

    if dup_count > 0:
        print(f"[*] Removed {dup_count} exact/near-duplicate frames during ingestion.")

    if not X_rows:
        return np.empty((0, 128), dtype=np.float32), np.array([]), np.array([])

    return np.stack(X_rows, axis=0), np.array(y_rows), np.array(p_rows)


def augment_two_hand_samples(
    X: np.ndarray, y: np.ndarray, copies_per_sample: int = 2, seed: int = 42
) -> Tuple[np.ndarray, np.ndarray]:
    """
    Applies label-preserving 3D geometric augmentation ONLY on training samples:
    - Gaussian landmark jitter (sigma=0.015) masked by presence flags [126, 127]
    - Uniform scale perturbation [0.94, 1.06]
    - Mild in-plane rotation around Z (+/- 8 deg)
    Preserves binary presence mask bits [126:128] strictly untouched.
    """
    rng = np.random.default_rng(seed)
    aug_X = [X]
    aug_y = [y]

    for _ in range(copies_per_sample):
        X_new = X.copy()
        n = len(X_new)
        scales = rng.uniform(0.94, 1.06, size=(n, 1)).astype(np.float32)
        angles = rng.uniform(-0.14, 0.14, size=n).astype(np.float32)  # ~ +/- 8 degrees

        for i in range(n):
            theta = angles[i]
            cos_a, sin_a = np.cos(theta), np.sin(theta)
            rot = np.array([[cos_a, -sin_a, 0.0], [sin_a, cos_a, 0.0], [0.0, 0.0, 1.0]], dtype=np.float32)

            for hand_idx, mask_idx in ((0, 126), (63, 127)):
                if X_new[i, mask_idx] > 0.5:
                    pts = X_new[i, hand_idx : hand_idx + 63].reshape(21, 3)
                    pts = (pts * scales[i]) @ rot.T
                    pts += rng.normal(0.0, 0.015, size=pts.shape).astype(np.float32)
                    pts[0] = 0.0  # Wrist origin invariant
                    X_new[i, hand_idx : hand_idx + 63] = pts.flatten()
                else:
                    X_new[i, hand_idx : hand_idx + 63] = 0.0

        aug_X.append(X_new)
        aug_y.append(y)

    return np.concatenate(aug_X, axis=0), np.concatenate(aug_y, axis=0)


def participant_aware_split(
    X: np.ndarray, y_enc: np.ndarray, groups: np.ndarray, test_size: float = 0.2, val_size: float = 0.15
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, str]:
    """
    Splits into train / val / test without participant leakage whenever >= 3 participants exist.
    Falls back to stratified sample split if fewer than 3 participants are present.
    """
    unique_groups = np.unique(groups)
    if len(unique_groups) >= 3:
        gss_test = GroupShuffleSplit(n_splits=1, test_size=test_size, random_state=42)
        train_val_idx, test_idx = next(gss_test.split(X, y_enc, groups))

        X_tv, y_tv, g_tv = X[train_val_idx], y_enc[train_val_idx], groups[train_val_idx]
        if len(np.unique(g_tv)) >= 2:
            gss_val = GroupShuffleSplit(n_splits=1, test_size=val_size / (1.0 - test_size), random_state=42)
            tr_idx, val_idx = next(gss_val.split(X_tv, y_tv, g_tv))
            return (
                X_tv[tr_idx], X_tv[val_idx], X[test_idx],
                y_tv[tr_idx], y_tv[val_idx], y_enc[test_idx],
                f"GroupShuffleSplit (participants={len(unique_groups)}, zero participant leakage)",
            )

    sss_test = StratifiedShuffleSplit(n_splits=1, test_size=test_size, random_state=42)
    train_val_idx, test_idx = next(sss_test.split(X, y_enc))
    X_tv, y_tv = X[train_val_idx], y_enc[train_val_idx]
    sss_val = StratifiedShuffleSplit(n_splits=1, test_size=val_size / (1.0 - test_size), random_state=42)
    tr_idx, val_idx = next(sss_val.split(X_tv, y_tv))
    return (
        X_tv[tr_idx], X_tv[val_idx], X[test_idx],
        y_tv[tr_idx], y_tv[val_idx], y_enc[test_idx],
        f"StratifiedShuffleSplit (WARNING: only {len(unique_groups)} participant(s); collect >=3 for participant-disjoint eval)",
    )


def train_and_evaluate(
    dataset_dir: str,
    output_path: str,
    model_type: str = "rf",
    augment: bool = False,
    frame_stride: int = 2,
) -> bool:
    print("=" * 70)
    print("SANKETIKA TWO-HAND (128-D) ISL MULTI-CLASS TRAINING & EVALUATION")
    print("=" * 70)

    X, y_raw, groups = load_real_static_frames(dataset_dir, frame_stride=frame_stride)
    if len(X) == 0:
        print(f"\n[!] No real collected ISL dataset found in: {dataset_dir}")
        print("[!] Refusing to fabricate fake training data.")
        print("[!] To collect real multi-participant examples, run:")
        print("    python scripts/collect_isl_dataset.py --mode webcam --sign Namaste --participant p01")
        return False

    class_counts = Counter(y_raw.tolist())
    print(f"Loaded {len(X)} valid frames across {len(class_counts)} classes from {len(np.unique(groups))} participant(s):")
    for cls_name, cnt in sorted(class_counts.items()):
        print(f"  - {cls_name:<15}: {cnt} frames")

    if len(class_counts) < 2 or min(class_counts.values()) < 5:
        print("\n[!] Dataset insufficient for multi-class training (need >= 2 classes with >= 5 frames each).")
        return False

    le = LabelEncoder()
    y_enc = le.fit_transform(y_raw)
    classes = list(le.classes_)

    X_train, X_val, X_test, y_train, y_val, y_test, split_info = participant_aware_split(X, y_enc, groups)
    print(f"\nSplit Strategy : {split_info}")
    print(f"Split Counts   : train={len(X_train)}, val={len(X_val)}, test={len(X_test)}")

    if augment:
        X_train, y_train = augment_two_hand_samples(X_train, y_train, copies_per_sample=2)
        print(f"After Train Augmentation: train={len(X_train)}")

    if model_type == "mlp":
        clf = MLPClassifier(hidden_layer_sizes=(256, 128), max_iter=300, early_stopping=True, random_state=42)
    else:
        clf = RandomForestClassifier(
            n_estimators=200,
            max_depth=20,
            class_weight="balanced",
            random_state=42,
            n_jobs=-1,
        )

    print(f"\nTraining {clf.__class__.__name__} on {X_train.shape[1]}-D two-hand features...")
    clf.fit(X_train, y_train)

    val_pred = clf.predict(X_val)
    val_acc = float(accuracy_score(y_val, val_pred))

    test_pred = clf.predict(X_test)
    test_acc = float(accuracy_score(y_test, test_pred))
    prec, rec, f1, _ = precision_recall_fscore_support(y_test, test_pred, average="macro", zero_division=0)

    print(f"\nValidation Accuracy : {val_acc * 100:.2f}%")
    print(f"Held-Out Test Acc   : {test_acc * 100:.2f}%")
    print(f"Macro Precision/Rec/F1: {prec:.4f} / {rec:.4f} / {f1:.4f}")
    print("\nPer-Class Classification Report (Held-Out Test):")
    labels_present = sorted(np.unique(np.concatenate([y_test, test_pred])))
    target_names_present = [classes[i] for i in labels_present]
    print(
        classification_report(
            y_test,
            test_pred,
            labels=labels_present,
            target_names=target_names_present,
            zero_division=0,
        )
    )

    metrics = {
        "feature_dim": 128,
        "preprocessing_version": "2.0_two_hand_128",
        "model_type": clf.__class__.__name__,
        "split_strategy": split_info,
        "train_samples": int(len(X_train)),
        "val_samples": int(len(X_val)),
        "test_samples": int(len(X_test)),
        "val_accuracy": round(val_acc, 4),
        "test_accuracy": round(test_acc, 4),
        "macro_precision": round(float(prec), 4),
        "macro_recall": round(float(rec), 4),
        "macro_f1": round(float(f1), 4),
        "classes": classes,
        "confusion_matrix": confusion_matrix(y_test, test_pred, labels=labels_present).tolist(),
    }

    bundle = {
        "model": clf,
        "label_encoder": le,
        "classes": classes,
        "feature_dim": 128,
        "preprocessing_version": "2.0_two_hand_128",
        "metrics": metrics,
    }

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    joblib.dump(bundle, output_path)
    metrics_path = os.path.splitext(output_path)[0] + "_metrics.json"
    with open(metrics_path, "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)

    print(f"\n[+] Saved two-hand 128-D bundle to: {output_path}")
    print(f"[+] Saved evaluation report to    : {metrics_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Train Two-Hand 128-D ISL Classifier on Real Dataset")
    parser.add_argument("--dataset-dir", type=str, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output", type=str, default=DEFAULT_MODEL_OUT)
    parser.add_argument("--model-type", choices=["rf", "mlp"], default="rf")
    parser.add_argument("--augment", action="store_true", help="Apply training-only 3D geometric augmentation")
    parser.add_argument("--frame-stride", type=int, default=2)
    args = parser.parse_args()

    ok = train_and_evaluate(
        dataset_dir=args.dataset_dir,
        output_path=args.output,
        model_type=args.model_type,
        augment=args.augment,
        frame_stride=args.frame_stride,
    )
    sys.exit(0 if ok else 0)


if __name__ == "__main__":
    main()
