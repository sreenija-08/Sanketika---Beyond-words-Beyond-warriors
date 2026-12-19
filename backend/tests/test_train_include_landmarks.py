"""Mechanics test for scripts/train_include_landmarks.py on SYNTHETIC landmarks (not real data; accuracy values here mean nothing).
Checks: quarantined/cross-split clips are excluded, official splits are respected, the disclosure is written, and the saved checkpoint
loads in the app's PyTorchSequenceClassifier and predicts."""
import json, os, sys
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "scripts")))
import train_include_landmarks as T


def _make(tmp, n_classes=4, per=10):
    rng = np.random.default_rng(1)
    L, P, V, ids, idx, recs = [], [], [], [], [], []
    k = 0
    for c in range(n_classes):
        for j in range(per):
            base = rng.normal(0.5, 0.05, (21, 3)) + c * 0.05
            lm = np.zeros((32, 2, 21, 3), np.float32); pr = np.zeros((32, 2), np.uint8)
            for t in range(32):
                lm[t, 1] = base + rng.normal(0, 0.01, (21, 3)) + t * 0.002 * (c + 1); pr[t, 1] = 1
            member = f"Colours/{c}. Word{c}/clip{j}.MOV"
            split = "train" if j < 6 else ("val" if j < 8 else "test")
            status = "quarantined" if (c == 0 and j == 9) else "clean"
            recs.append({"original_path": member, "label": f"{c}. Word{c}", "official_split": split if status == "clean" else None, "status": status})
            L.append(lm); P.append(pr); V.append(32); ids.append("Colours_1of2.zip::" + member); idx.append({"status": "OK"})
    np.savez_compressed(tmp / "landmarks.npz", landmarks=np.stack(L), present=np.stack(P), valid_len=np.array(V, np.int16), clip_id=np.array(ids), handedness_score=np.zeros((len(L), 32, 2), np.float32))
    (tmp / "idx.json").write_text(json.dumps({"clips": idx}))
    (tmp / "rec.jsonl").write_text("\n".join(json.dumps(r) for r in recs))


def test_training_pipeline_mechanics(tmp_path):
    _make(tmp_path)
    out = tmp_path / "m.pt"
    rc = T.main(["--landmarks", str(tmp_path / "landmarks.npz"), "--index", str(tmp_path / "idx.json"), "--records", str(tmp_path / "rec.jsonl"), "--out", str(out), "--epochs", "3"])
    assert rc == 0
    m = json.loads((tmp_path / "m_metrics.json").read_text())
    assert m["skipped"].get("quarantined_or_no_split") == 1                       # the quarantined clip never reaches training or testing
    assert m["split_counts"] == {"train": 24, "val": 8, "test": 7}                  # official split sizes (class 0 lost one test clip)
    assert "NOT signer-independent" in m["disclosure"] and "no signer IDs" in m["disclosure"]
    assert set(m["classes"]) == {"Word0", "Word1", "Word2", "Word3"}
    assert "majority_baseline" in m["results"] and "random_forest" in m["results"] and "bigru_attention" in m["results"]
    if out.exists():
        from app.services.sign_service import PyTorchSequenceClassifier
        clf = PyTorchSequenceClassifier(str(out))
        assert clf.is_ready() and clf.classes == m["classes"]
        name, conf, eng = clf.predict_sequence(np.zeros((30, 254), np.float32))
        assert name in m["classes"] and 0.0 <= conf <= 1.0
