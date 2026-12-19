"""
Temporal Neural Sequence Architectures for Continuous Indian Sign Language (ISL) Recognition.

Supports two paradigms matching the dataset granularity:
1. `ISLTemporalGRU` / `ISLTemporalLSTM`:
   Window/clip classification across T frames using 254-D spatio-temporal vectors
   (128 spatial two-hand landmarks + 126 frame-to-frame velocity deltas) + Temporal Attention.
2. `ISLContinuousCTCModel`:
   Unsegmented continuous sequence-to-sequence alignment using BiGRU + Connectionist Temporal
   Classification (CTC). Predicts frame-level gloss distributions `(B, T, C+1)` with a blank token
   at index 0 and decodes variable-length sign gloss sequences without pre-segmented word boundaries.

Architecture Rationale:
- BiGRU has ~35% fewer parameters than LSTM and avoids the high sample-complexity overfitting
  of Transformers on low/medium-scale multi-participant ISL datasets while executing in < 5 ms on CPU.
"""

from typing import List, Optional

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    np = None
    NUMPY_AVAILABLE = False

try:
    import torch
    import torch.nn as nn
    PYTORCH_AVAILABLE = True
except ImportError:
    torch = None
    nn = None
    PYTORCH_AVAILABLE = False


TEMPORAL_INPUT_DIM = 254
SPATIAL_TWO_HAND_DIM = 128


def compute_temporal_feature_sequence(spatial_sequence: "np.ndarray") -> "np.ndarray":
    """
    Converts a variable-length (T, 128) two-hand spatial sequence into (T, 254)
    spatio-temporal features by appending 126 frame-to-frame velocity deltas
    masked cleanly when either frame lacks the hand.
    """
    if not NUMPY_AVAILABLE:
        raise RuntimeError("numpy is required to compute temporal feature sequences.")

    seq = np.asarray(spatial_sequence, dtype=np.float32)
    if seq.ndim != 2 or seq.shape[1] != SPATIAL_TWO_HAND_DIM:
        raise ValueError(f"Expected spatial sequence shape (T, {SPATIAL_TWO_HAND_DIM}), got {seq.shape}")

    T = seq.shape[0]
    deltas = np.zeros((T, 126), dtype=np.float32)
    if T > 1:
        raw_delta = seq[1:, :126] - seq[:-1, :126]
        left_both = (seq[1:, 126] > 0.5) & (seq[:-1, 126] > 0.5)
        right_both = (seq[1:, 127] > 0.5) & (seq[:-1, 127] > 0.5)

        deltas[1:, :63] = raw_delta[:, :63] * left_both[:, None].astype(np.float32)
        deltas[1:, 63:126] = raw_delta[:, 63:126] * right_both[:, None].astype(np.float32)

    return np.concatenate([seq, deltas], axis=1).astype(np.float32)


def ctc_greedy_decode(
    frame_logits: "torch.Tensor", classes: List[str], blank_idx: int = 0
) -> List[List[str]]:
    """
    Greedy CTC decoder collapsing adjacent duplicate frame predictions and removing <blank> tokens.
    `classes` maps index `idx - 1` (since index 0 is blank).
    """
    if not PYTORCH_AVAILABLE or torch is None:
        return []

    pred_indices = torch.argmax(frame_logits, dim=-1).cpu().tolist()  # (B, T)
    decoded_batch: List[List[str]] = []
    for seq in pred_indices:
        tokens: List[str] = []
        prev = None
        for idx in seq:
            if idx != blank_idx and idx != prev:
                class_pos = idx - 1
                if 0 <= class_pos < len(classes):
                    tokens.append(classes[class_pos])
            prev = idx
        decoded_batch.append(tokens)
    return decoded_batch


if PYTORCH_AVAILABLE:

    class TemporalAttentionPool(nn.Module):
        """Soft attention pooling focusing on informative sign stroke/hold frames."""

        def __init__(self, hidden_dim: int):
            super().__init__()
            self.attn = nn.Sequential(
                nn.Linear(hidden_dim, hidden_dim // 2),
                nn.Tanh(),
                nn.Linear(hidden_dim // 2, 1),
            )

        def forward(self, hidden_states: "torch.Tensor") -> "torch.Tensor":
            scores = self.attn(hidden_states)
            weights = torch.softmax(scores, dim=1)
            return torch.sum(hidden_states * weights, dim=1)

    class ISLTemporalGRU(nn.Module):
        """
        Bidirectional GRU + Temporal Attention Classifier for variable-length 2-hand ISL clips.
        Input shape: (Batch, SeqLen, 254) or (Batch, SeqLen, 128).
        """

        def __init__(
            self,
            num_classes: int,
            input_dim: int = TEMPORAL_INPUT_DIM,
            hidden_dim: int = 128,
            num_layers: int = 2,
            dropout: float = 0.3,
        ):
            super().__init__()
            self.input_dim = input_dim
            self.hidden_dim = hidden_dim
            self.num_classes = num_classes

            self.input_proj = nn.Sequential(
                nn.Linear(input_dim, hidden_dim),
                nn.LayerNorm(hidden_dim),
                nn.ReLU(),
                nn.Dropout(dropout * 0.5),
            )
            self.gru = nn.GRU(
                input_size=hidden_dim,
                hidden_size=hidden_dim,
                num_layers=num_layers,
                batch_first=True,
                bidirectional=True,
                dropout=dropout if num_layers > 1 else 0.0,
            )
            self.attn_pool = TemporalAttentionPool(hidden_dim * 2)
            self.classifier = nn.Sequential(
                nn.Dropout(dropout),
                nn.Linear(hidden_dim * 2, hidden_dim),
                nn.ReLU(),
                nn.Dropout(dropout * 0.5),
                nn.Linear(hidden_dim, num_classes),
            )

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            proj = self.input_proj(x)
            seq_out, _ = self.gru(proj)
            context = self.attn_pool(seq_out)
            return self.classifier(context)

    class ISLContinuousCTCModel(nn.Module):
        """
        Continuous unsegmented ISL BiGRU + CTC sequence recognizer.
        Outputs `(Batch, T, num_classes + 1)` log-probabilities/logits where index 0 is CTC <blank>.
        Supports variable-length continuous sentence videos without frame-level segmentation.
        """

        def __init__(
            self,
            num_classes: int,
            input_dim: int = TEMPORAL_INPUT_DIM,
            hidden_dim: int = 128,
            num_layers: int = 2,
            dropout: float = 0.3,
        ):
            super().__init__()
            self.input_dim = input_dim
            self.hidden_dim = hidden_dim
            self.num_classes = num_classes

            self.input_proj = nn.Sequential(
                nn.Linear(input_dim, hidden_dim),
                nn.LayerNorm(hidden_dim),
                nn.ReLU(),
                nn.Dropout(dropout * 0.5),
            )
            self.gru = nn.GRU(
                input_size=hidden_dim,
                hidden_size=hidden_dim,
                num_layers=num_layers,
                batch_first=True,
                bidirectional=True,
                dropout=dropout if num_layers > 1 else 0.0,
            )
            self.frame_head = nn.Linear(hidden_dim * 2, num_classes + 1)

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            proj = self.input_proj(x)
            seq_out, _ = self.gru(proj)
            return self.frame_head(seq_out)

    class ISLTemporalLSTM(nn.Module):
        """Optional BiLSTM baseline for architecture comparison against BiGRU."""

        def __init__(
            self,
            num_classes: int,
            input_dim: int = TEMPORAL_INPUT_DIM,
            hidden_dim: int = 128,
            num_layers: int = 2,
            dropout: float = 0.3,
        ):
            super().__init__()
            self.input_dim = input_dim
            self.num_classes = num_classes
            self.lstm = nn.LSTM(
                input_size=input_dim,
                hidden_size=hidden_dim,
                num_layers=num_layers,
                batch_first=True,
                bidirectional=True,
                dropout=dropout if num_layers > 1 else 0.0,
            )
            self.classifier = nn.Sequential(
                nn.Dropout(dropout),
                nn.Linear(hidden_dim * 2, num_classes),
            )

        def forward(self, x: "torch.Tensor") -> "torch.Tensor":
            out, _ = self.lstm(x)
            pooled = torch.mean(out, dim=1)
            return self.classifier(pooled)

else:
    ISLTemporalGRU = None  # type: ignore
    ISLContinuousCTCModel = None  # type: ignore
    ISLTemporalLSTM = None  # type: ignore
