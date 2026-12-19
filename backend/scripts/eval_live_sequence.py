"""End-to-end check of the LIVE sequence pipeline (app.services.sequence_service) with held-out INCLUDE clips fed frame by frame, exactly as the browser
streams them. Reports per-clip: the first recognised word and whether it equals the label. Test split only; uses the same clean records as training.
Not signer-independent (see train_include_landmarks.py)."""
import argparse, json, os, sys
from collections import Counter
import numpy as np
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))
from scripts.train_include_landmarks import clean_label, load_records  # noqa: E402


def frames_of(lm, present, valid_len):
    for t in range(int(valid_len)):
        l = [{"x": float(p[0]), "y": float(p[1]), "z": float(p[2])} for p in lm[t, 0]] if present[t, 0] else None
        r = [{"x": float(p[0]), "y": float(p[1]), "z": float(p[2])} for p in lm[t, 1]] if present[t, 1] else None
        yield l, r


def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--landmarks", required=True); ap.add_argument("--records", required=True); ap.add_argument("--split", default="test")
    ap.add_argument("--out", default=None); ap.add_argument("--variant", choices=["app_default", "hybrid", "gru_only", "gru_min20"], default="app_default")
    ap.add_argument("--geo-min", type=float, default=None, help="analysis only: with --variant hybrid, accept the geometric answer only if its (hard-coded rule) confidence >= this")
    a = ap.parse_args(argv)
    from app.schemas.sign_recognition import PredictSequenceRequest
    from app.services.sequence_service import sequence_service
    from app.services.sign_service import sign_service
    if a.variant == "hybrid":
        from app.core.config import settings
        settings.SEQUENCE_GEOMETRIC_FALLBACK = True
        if a.geo_min is not None:
            _orig_geo = sign_service.classify_two_hands
            sign_service.classify_two_hands = lambda l, r: (lambda o: o if o[1] >= a.geo_min else ("Uncertain", 0.0, o[2]))(_orig_geo(l, r))
    if a.variant == "app_default":                  # app_default = whatever the shipped setting is; make that explicit in the output
        from app.core.config import settings as _s
        print("shipped SEQUENCE_GEOMETRIC_FALLBACK =", _s.SEQUENCE_GEOMETRIC_FALLBACK, file=sys.stderr)
    if a.variant in ("gru_only", "gru_min20"):      # emulate policies by wrapping the two classifiers (analysis only; the app code is not changed)
        sign_service.classify_two_hands = lambda l, r: ("Uncertain", 0.0, "none")
    if a.variant == "gru_min20":
        orig = sign_service.pytorch_classifier.predict_sequence
        sign_service.pytorch_classifier.predict_sequence = lambda seq: orig(seq) if len(seq) >= 20 else ("Uncertain", 0.0, "pytorch_gru")
    d = np.load(a.landmarks); recs = load_records(a.records); rows = []
    for i, cid in enumerate(str(x) for x in d["clip_id"]):
        r = recs.get(cid.split("::", 1)[1])
        if not r or r["status"] != "clean" or r["official_split"] != a.split:
            continue
        sid = f"eval-{i}"; first, seen, last = None, Counter(), None
        for k, (l, rt) in enumerate(frames_of(d["landmarks"][i], d["present"][i], d["valid_len"][i])):
            res = sequence_service.predict_sequence(PredictSequenceRequest(session_id=sid, left_hand=l, right_hand=rt, reset=(k == 0)))
            if res.sign and res.status in ("recognized", "sentence_completed") and res.new_token_emitted and first is None:
                first = res.sign
            if res.sign:
                seen[res.sign] += 1
            last = res
        top = seen.most_common(1)[0][0] if seen else None
        rows.append({"label": clean_label(r["label"]), "first_emitted": first, "most_frequent": top, "engine": last.engine_mode if last else None})
    n = len(rows); ok_first = sum(1 for x in rows if x["first_emitted"] == x["label"]); ok_top = sum(1 for x in rows if x["most_frequent"] == x["label"])
    none = sum(1 for x in rows if x["first_emitted"] is None)
    out = {"clips": n, "first_emitted_correct": ok_first, "most_frequent_correct": ok_top, "no_token_emitted": none,
           "first_emitted_accuracy": round(ok_first / n, 4) if n else None, "most_frequent_accuracy": round(ok_top / n, 4) if n else None,
           "note": "Live-pipeline replay of held-out clips; official split is not signer-independent."}
    print(json.dumps(out))
    if a.out:
        open(a.out, "w", encoding="utf-8").write(json.dumps({**out, "rows": rows}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
