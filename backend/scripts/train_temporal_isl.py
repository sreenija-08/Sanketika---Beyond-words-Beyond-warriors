"""
Sanketika Continuous Temporal ISL Sequence Training Pipeline (PyTorch BiGRU / BiLSTM / CTC).

Supports two training modes on REAL collected `.npz` sequences:
1. `--mode clip` (default): Window/clip sequence classification using `ISLTemporalGRU` or `ISLTemporalLSTM`.
2. `--mode ctc`: Continuous unsegmented sequence-to-sequence recognition using `ISLContinuousCTCModel`
                 trained with `nn.CTCLoss` on variable-length `(video_frames, gloss_sequence)` pairs!

Strictly refuses to fabricate fake videos, labels, or metrics when no real dataset exists.
"""

import argparse
from collections import Counter
import json
import os
import sys
from typing import Dict, List, Tuple

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset
from sklearn.metrics import accuracy_score, classification_report, precision_recall_fscore_support
from sklearn.model_selection import GroupShuffleSplit, StratifiedShuffleSplit
from sklearn.preprocessing import LabelEncoder

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.ml.temporal_model import (
    ISLContinuousCTCModel,
    ISLTemporalGRU,
    ISLTemporalLSTM,
    TEMPORAL_INPUT_DIM,
    compute_temporal_feature_sequence,
    ctc_greedy_decode,
)

DEFAULT_DATASET_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "isl_dataset")
)
DEFAULT_MODEL_OUT = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "models", "isl_pytorch_gru.pt")
)


def resample_sequence(seq_128: np.ndarray, target_len: int = 30) -> np.ndarray:
    """Uniformly resamples or pads a (T, 128) sequence to (target_len, 128)."""
    T = len(seq_128)
    if T == target_len:
        return seq_128.astype(np.float32)
    if T > target_len:
        indices = np.linspace(0, T - 1, target_len).astype(int)
        return seq_128[indices].astype(np.float32)
    pad = np.repeat(seq_128[-1:], target_len - T, axis=0)
    return np.concatenate([seq_128, pad], axis=0).astype(np.float32)


def load_real_sequences(
    dataset_dir: str, seq_len: int = 30, ctc_mode: bool = False
) -> Tuple[List[np.ndarray], List[List[str]], np.ndarray]:
    if not os.path.isdir(dataset_dir):
        return [], [], np.array([])

    seqs: List[np.ndarray] = []
    gloss_lists: List[List[str]] = []
    pids: List[str] = []

    for root, _, files in os.walk(dataset_dir):
        for fname in sorted(files):
            if not fname.endswith(".npz"):
                continue
            fpath = os.path.join(root, fname)
            try:
                data = np.load(fpath, allow_pickle=False)
                raw = np.asarray(data["spatial_128"], dtype=np.float32)
                if raw.ndim != 2 or raw.shape[1] != 128 or len(raw) < 5:
                    continue

                if ctc_mode:
                    # Preserve variable length frames (bounded cleanly) for CTC sequence alignment
                    feat_254 = compute_temporal_feature_sequence(raw)
                    glosses = (
                        [str(g).strip().upper() for g in data["gloss_sequence"].tolist()]
                        if "gloss_sequence" in data
                        else [str(data["sign_label"].item()).strip().upper()]
                    )
                else:
                    fixed_128 = resample_sequence(raw, target_len=seq_len)
                    feat_254 = compute_temporal_feature_sequence(fixed_128)
                    glosses = [str(data["sign_label"].item())]

                seqs.append(feat_254)
                gloss_lists.append(glosses)
                pids.append(str(data["participant_id"].item()))
            except Exception as exc:
                print(f"[!] Skipping '{fpath}': {exc}")

    return seqs, gloss_lists, np.array(pids)


def _augment_spatial_noise(seq_254: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    spatial = seq_254[:, :128].copy()
    T = len(spatial)
    noise = rng.normal(0.0, 0.012, size=(T, 126)).astype(np.float32)
    noise[:, :63] *= spatial[:, 126:127]
    noise[:, 63:126] *= spatial[:, 127:128]
    spatial[:, :126] += noise
    return compute_temporal_feature_sequence(spatial)


def _levenshtein(a: List[str], b: List[str]) -> int:
    dp = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        new_dp = [i]
        for j, cb in enumerate(b, 1):
            cost = 0 if ca == cb else 1
            new_dp.append(min(dp[j] + 1, new_dp[-1] + 1, dp[j - 1] + cost))
        dp = new_dp
    return dp[-1]


def train_clip_mode(
    seqs: List[np.ndarray],
    gloss_lists: List[List[str]],
    groups: np.ndarray,
    output_path: str,
    arch: str = "gru",
    seq_len: int = 30,
    epochs: int = 35,
    batch_size: int = 16,
    lr: float = 1e-3,
    augment: bool = False,
) -> bool:
    X = np.stack(seqs, axis=0)
    y_raw = np.array([g[0] for g in gloss_lists])
    counts = Counter(y_raw.tolist())

    if len(counts) < 2 or min(counts.values()) < 3:
        print("[!] Insufficient clip dataset (need >= 2 classes with >= 3 sequences each).")
        return False

    le = LabelEncoder()
    y_enc = le.fit_transform(y_raw)
    classes = list(le.classes_)

    if len(np.unique(groups)) >= 3:
        gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
        tr_idx, te_idx = next(gss.split(X, y_enc, groups))
        split_note = f"GroupShuffleSplit (participants={len(np.unique(groups))})"
    else:
        sss = StratifiedShuffleSplit(n_splits=1, test_size=0.2, random_state=42)
        tr_idx, te_idx = next(sss.split(X, y_enc))
        split_note = "StratifiedShuffleSplit (<3 participants)"

    X_train, y_train = X[tr_idx], y_enc[tr_idx]
    X_test, y_test = X[te_idx], y_enc[te_idx]

    if augment:
        rng = np.random.default_rng(42)
        aug_x = [X_train]
        aug_y = [y_train]
        for _ in range(2):
            aug_x.append(np.stack([_augment_spatial_noise(s, rng) for s in X_train], axis=0))
            aug_y.append(y_train)
        X_train = np.concatenate(aug_x, axis=0)
        y_train = np.concatenate(aug_y, axis=0)

    model = (
        ISLTemporalLSTM(num_classes=len(classes), input_dim=TEMPORAL_INPUT_DIM)
        if arch == "lstm"
        else ISLTemporalGRU(num_classes=len(classes), input_dim=TEMPORAL_INPUT_DIM)
    )
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    criterion = nn.CrossEntropyLoss()
    loader = DataLoader(
        TensorDataset(torch.from_numpy(X_train), torch.from_numpy(y_train).long()),
        batch_size=batch_size,
        shuffle=True,
    )

    model.train()
    for epoch in range(1, epochs + 1):
        total_loss = 0.0
        for bx, by in loader:
            optimizer.zero_grad()
            loss = criterion(model(bx), by)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item()) * len(bx)
        if epoch % 10 == 0 or epoch == epochs:
            print(f"Epoch {epoch:>3}/{epochs} | Train Loss: {total_loss / max(len(X_train), 1):.4f}")

    model.eval()
    with torch.no_grad():
        test_pred = torch.argmax(model(torch.from_numpy(X_test)), dim=1).numpy()

    acc = float(accuracy_score(y_test, test_pred))
    prec, rec, f1, _ = precision_recall_fscore_support(y_test, test_pred, average="macro", zero_division=0)
    print(f"\nSplit: {split_note}")
    print(f"Held-Out Accuracy: {acc * 100:.2f}% | Macro F1: {f1:.4f}")
    labels_present = sorted(np.unique(np.concatenate([y_test, test_pred])))
    print(classification_report(y_test, test_pred, labels=labels_present, target_names=[classes[i] for i in labels_present], zero_division=0))

    metrics = {
        "mode": "clip",
        "arch": arch,
        "input_dim": TEMPORAL_INPUT_DIM,
        "seq_len": seq_len,
        "split": split_note,
        "test_accuracy": round(acc, 4),
        "macro_precision": round(float(prec), 4),
        "macro_recall": round(float(rec), 4),
        "macro_f1": round(float(f1), 4),
        "classes": classes,
    }
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "classes": classes,
            "input_dim": TEMPORAL_INPUT_DIM,
            "hidden_dim": 128,
            "num_layers": 2,
            "arch": arch,
            "metrics": metrics,
        },
        output_path,
    )
    with open(os.path.splitext(output_path)[0] + "_metrics.json", "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2)
    print(f"[+] Saved clip temporal model to: {output_path}")
    return True


def train_ctc_mode(
    seqs: List[np.ndarray],
    gloss_lists: List[List[str]],
    groups: np.ndarray,
    output_path: str,
    epochs: int = 40,
    lr: float = 1e-3,
) -> bool:
    """Trains continuous unsegmented BiGRU + CTC model on variable-length sentence videos."""
    sentence_indices = [i for i, g in enumerate(gloss_lists) if len(g) >= 2]
    if len(sentence_indices) < 4:
        print(
            f"[!] Only {len(sentence_indices)} multi-gloss continuous sentence video(s) found.\n"
            "[!] CTC continuous training requires real multi-sign sentence videos collected via:\n"
            "    python scripts/collect_isl_dataset.py --mode webcam --glosses 'DOCTOR,HELP' --sentence 'Please call a doctor for help.'"
        )
        return False

    vocab = sorted({tok for gl in gloss_lists for tok in gl})
    token_to_id = {tok: idx + 1 for idx, tok in enumerate(vocab)}  # 0 reserved for CTC <blank>

    n = len(seqs)
    split_pt = max(1, int(n * 0.8))
    train_idx = list(range(split_pt))
    test_idx = list(range(split_pt, n))

    model = ISLContinuousCTCModel(num_classes=len(vocab), input_dim=TEMPORAL_INPUT_DIM)
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=1e-4)
    ctc_loss = nn.CTCLoss(blank=0, zero_infinity=True)

    model.train()
    for epoch in range(1, epochs + 1):
        total_loss = 0.0
        for idx in train_idx:
            x = torch.from_numpy(seqs[idx]).unsqueeze(0)  # (1, T, 254)
            target = torch.tensor([token_to_id[t] for t in gloss_lists[idx]], dtype=torch.long)
            if x.shape[1] < len(target):
                continue
            optimizer.zero_grad()
            log_probs = torch.log_softmax(model(x), dim=-1).permute(1, 0, 2)  # (T, 1, C+1)
            in_len = torch.tensor([x.shape[1]], dtype=torch.long)
            tgt_len = torch.tensor([len(target)], dtype=torch.long)
            loss = ctc_loss(log_probs, target, in_len, tgt_len)
            loss.backward()
            optimizer.step()
            total_loss += float(loss.item())
        if epoch % 10 == 0 or epoch == epochs:
            print(f"CTC Epoch {epoch:>3}/{epochs} | Loss: {total_loss / max(len(train_idx), 1):.4f}")

    model.eval()
    edit_errors = 0
    total_tokens = 0
    exact_matches = 0
    with torch.no_grad():
        for idx in test_idx:
            x = torch.from_numpy(seqs[idx]).unsqueeze(0)
            pred_seq = ctc_greedy_decode(model(x), vocab, blank_idx=0)[0]
            ref_seq = gloss_lists[idx]
            edit_errors += _levenshtein(pred_seq, ref_seq)
            total_tokens += len(ref_seq)
            if pred_seq == ref_seq:
                exact_matches += 1

    wer = edit_errors / max(total_tokens, 1)
    print(f"\nHeld-Out Continuous Sequence WER: {wer:.4f} | Exact Sentence Match: {exact_matches}/{len(test_idx)}")
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    torch.save(
        {
            "model_state_dict": model.state_dict(),
            "classes": vocab,
            "input_dim": TEMPORAL_INPUT_DIM,
            "hidden_dim": 128,
            "num_layers": 2,
            "arch": "ctc_gru",
            "metrics": {"wer": round(wer, 4), "exact_matches": exact_matches, "test_count": len(test_idx)},
        },
        output_path,
    )
    print(f"[+] Saved continuous CTC BiGRU model to: {output_path}")
    return True


def main():
    parser = argparse.ArgumentParser(description="Train PyTorch Temporal BiGRU/LSTM/CTC ISL Sequence Model")
    parser.add_argument("--dataset-dir", type=str, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--output", type=str, default=DEFAULT_MODEL_OUT)
    parser.add_argument("--mode", choices=["clip", "ctc"], default="clip")
    parser.add_argument("--arch", choices=["gru", "lstm"], default="gru")
    parser.add_argument("--seq-len", type=int, default=30)
    parser.add_argument("--epochs", type=int, default=35)
    parser.add_argument("--augment", action="store_true")
    args = parser.parse_args()

    print("=" * 70)
    print(f"SANKETIKA TEMPORAL TRAINING ({args.mode.upper()} | {args.arch.upper()} | 254-D)")
    print("=" * 70)

    seqs, gloss_lists, groups = load_real_sequences(args.dataset_dir, seq_len=args.seq_len, ctc_mode=(args.mode == "ctc"))
    if not seqs:
        print(f"\n[!] No real collected ISL sequences found in: {args.dataset_dir}")
        print("[!] Refusing to fabricate fake videos or labels.")
        print("[!] Collect real sequences first using scripts/collect_isl_dataset.py.")
        return

    if args.mode == "ctc":
        train_ctc_mode(seqs, gloss_lists, groups, args.output, epochs=args.epochs)
    else:
        train_clip_mode(
            seqs, gloss_lists, groups, args.output,
            arch=args.arch, seq_len=args.seq_len, epochs=args.epochs, augment=args.augment
        )


if __name__ == "__main__":
    main()
