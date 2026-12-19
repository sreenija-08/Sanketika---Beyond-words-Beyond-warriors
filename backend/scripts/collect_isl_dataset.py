"""
Sanketika Real ISL Dataset Collection, Video Extraction & Audit Pipeline.

Supports:
1. `--mode webcam`    : Interactive webcam recorder capturing isolated signs OR continuous sentence videos.
2. `--mode video_dir` : Batch extraction from labeled videos (with optional `annotations.json` sentence manifest).
3. `--mode audit`     : Audits videos, sign classes, continuous sentence samples, signers, angles, lighting, and duplicates.

Each `.npz` sample stores:
- `spatial_128`: `(T, 128)` normalized Left+Right 21 landmarks + [left_present, right_present] mask
- `sign_label`: primary label or joined glosses
- `gloss_sequence`: array of ordered glosses (1 item for word clip, >=2 for continuous sentence)
- `sentence_annotation`: full sentence text annotation
- `sample_type`: `"isolated_word"` or `"continuous_sentence"`
- `participant_id`, `handedness_type`, `camera_angle`, `lighting`, `fps`

Never fabricates synthetic videos or labels.
"""

import argparse
from collections import Counter, defaultdict
from datetime import datetime
import hashlib
import json
import os
import sys
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.utils.landmark_extractor import OPENCV_AVAILABLE, landmark_extractor

try:
    import cv2
except ImportError:
    cv2 = None


DEFAULT_DATASET_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "data", "isl_dataset")
)


def save_sequence_sample(
    output_dir: str,
    sign_label: str,
    participant_id: str,
    spatial_seq: np.ndarray,
    fps: float = 20.0,
    gloss_sequence: Optional[List[str]] = None,
    sentence_annotation: str = "",
    camera_angle: str = "front",
    lighting: str = "standard",
) -> str:
    """Saves a validated (T, 128) word or continuous-sentence sample to `.npz`."""
    clean_sign = sign_label.strip() or "Unlabeled"
    clean_pid = participant_id.strip() or "unknown_participant"
    glosses = [g.strip().upper() for g in (gloss_sequence or [clean_sign]) if g and g.strip()]
    sample_type = "continuous_sentence" if len(glosses) > 1 or bool(sentence_annotation.strip()) else "isolated_word"

    sub_folder = "sentences" if sample_type == "continuous_sentence" else clean_sign
    target_dir = os.path.join(output_dir, sub_folder)
    os.makedirs(target_dir, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    filename = f"{clean_pid}_{ts}.npz"
    out_path = os.path.join(target_dir, filename)

    left_ratio = float(np.mean(spatial_seq[:, 126])) if len(spatial_seq) else 0.0
    right_ratio = float(np.mean(spatial_seq[:, 127])) if len(spatial_seq) else 0.0
    both_ratio = float(np.mean((spatial_seq[:, 126] > 0.5) & (spatial_seq[:, 127] > 0.5))) if len(spatial_seq) else 0.0
    handedness_type = "two_hand" if both_ratio >= 0.35 else "one_hand"

    np.savez_compressed(
        out_path,
        spatial_128=spatial_seq.astype(np.float32),
        sign_label=np.array(clean_sign),
        gloss_sequence=np.array(glosses),
        sentence_annotation=np.array(sentence_annotation.strip()),
        sample_type=np.array(sample_type),
        participant_id=np.array(clean_pid),
        handedness_type=np.array(handedness_type),
        camera_angle=np.array(camera_angle.strip()),
        lighting=np.array(lighting.strip()),
        fps=np.array(float(fps)),
        left_present_ratio=np.array(left_ratio),
        right_present_ratio=np.array(right_ratio),
        created_at=np.array(datetime.utcnow().isoformat()),
    )
    return out_path


def extract_sequence_from_video(video_path: str, max_frames: int = 240) -> Optional[Tuple[np.ndarray, float]]:
    """Extracts real two-hand 128-D MediaPipe sequence from a labeled video file."""
    if not OPENCV_AVAILABLE or cv2 is None:
        raise RuntimeError("OpenCV (cv2) is required for video extraction.")
    if not landmark_extractor.is_image_extraction_ready:
        raise RuntimeError(
            f"MediaPipe HandLandmarker is not ready ({landmark_extractor.init_error}). "
            "Ensure mediapipe and models/hand_landmarker.task are present."
        )

    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        print(f"[!] Could not open video: {video_path}")
        return None

    fps = float(cap.get(cv2.CAP_PROP_FPS) or 20.0)
    frames_128: List[np.ndarray] = []

    try:
        while len(frames_128) < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            extraction = landmark_extractor.extract_two_hands(frame)
            if extraction.detected:
                vec = landmark_extractor.normalize_two_hands(
                    extraction.left_hand,
                    extraction.right_hand,
                    include_presence_mask=True,
                )
                frames_128.append(np.asarray(vec, dtype=np.float32))
    finally:
        cap.release()

    if len(frames_128) < 5:
        print(f"[!] Skipping '{video_path}': only {len(frames_128)} frames had valid hand detections.")
        return None

    return np.stack(frames_128, axis=0), fps


def run_video_dir_import(input_dir: str, output_dir: str, max_frames: int = 240) -> int:
    """
    Walks `<input_dir>/<sign_label>/<participant_id>_*.mp4` or reads `<input_dir>/annotations.json`
    for continuous sentence videos (`[{file, participant_id, gloss_sequence, sentence, angle, lighting}]`).
    """
    if not os.path.isdir(input_dir):
        print(f"[!] Input video directory does not exist: {input_dir}")
        return 0

    manifest_path = os.path.join(input_dir, "annotations.json")
    saved_count = 0

    if os.path.exists(manifest_path):
        with open(manifest_path, "r", encoding="utf-8") as fh:
            entries = json.load(fh)
        for item in entries:
            rel_file = item.get("file", "")
            video_path = os.path.join(input_dir, rel_file)
            if not os.path.exists(video_path):
                print(f"[!] Missing annotated video: {video_path}")
                continue
            glosses = item.get("gloss_sequence") or []
            sentence = item.get("sentence", "")
            label = item.get("sign_label") or ("_".join(glosses) if glosses else "Sentence")
            pid = item.get("participant_id", "p01")
            res = extract_sequence_from_video(video_path, max_frames=max_frames)
            if res is not None:
                seq, fps = res
                out_path = save_sequence_sample(
                    output_dir,
                    sign_label=label,
                    participant_id=pid,
                    spatial_seq=seq,
                    fps=fps,
                    gloss_sequence=glosses,
                    sentence_annotation=sentence,
                    camera_angle=item.get("camera_angle", "front"),
                    lighting=item.get("lighting", "standard"),
                )
                saved_count += 1
                print(f"[+] Saved annotated sequence {out_path} ({seq.shape[0]} frames)")
        print(f"\nCompleted manifest video import: {saved_count} sequences saved to {output_dir}")
        return saved_count

    video_exts = (".mp4", ".avi", ".mov", ".mkv", ".webm")
    for sign_label in sorted(os.listdir(input_dir)):
        sign_path = os.path.join(input_dir, sign_label)
        if not os.path.isdir(sign_path):
            continue
        for fname in sorted(os.listdir(sign_path)):
            if not fname.lower().endswith(video_exts):
                continue
            video_path = os.path.join(sign_path, fname)
            participant_id = fname.split("_")[0] if "_" in fname else "p01"
            res = extract_sequence_from_video(video_path, max_frames=max_frames)
            if res is not None:
                seq, fps = res
                out_path = save_sequence_sample(output_dir, sign_label, participant_id, seq, fps=fps)
                saved_count += 1
                print(f"[+] Saved {out_path} ({seq.shape[0]} frames, {fps:.1f} FPS)")

    print(f"\nCompleted video import: {saved_count} sequences saved to {output_dir}")
    return saved_count


def run_webcam_collector(
    output_dir: str,
    sign_label: str,
    participant_id: str,
    num_samples: int = 10,
    frames_per_sample: int = 45,
    gloss_sequence: Optional[List[str]] = None,
    sentence_annotation: str = "",
    camera_angle: str = "front",
    lighting: str = "standard",
) -> int:
    """Interactive OpenCV + MediaPipe two-hand isolated or continuous sentence recorder."""
    if not OPENCV_AVAILABLE or cv2 is None:
        raise RuntimeError("OpenCV (cv2) is required for webcam data collection.")
    if not landmark_extractor.is_image_extraction_ready:
        raise RuntimeError(f"MediaPipe HandLandmarker not ready ({landmark_extractor.init_error}).")

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        raise RuntimeError("Could not open default webcam (device 0).")

    print("=" * 68)
    print(f"SANKETIKA ISL COLLECTOR | Label: '{sign_label}' | Participant: '{participant_id}'")
    if gloss_sequence:
        print(f"Continuous Glosses : {gloss_sequence}")
    if sentence_annotation:
        print(f"Sentence Target    : {sentence_annotation}")
    print(f"Target: {num_samples} samples x {frames_per_sample} frames | Angle: {camera_angle} | Lighting: {lighting}")
    print("Controls: [R] / [SPACE] to start recording | [Q] to quit")
    print("=" * 68)

    collected = 0
    recording = False
    recorded_frames: List[np.ndarray] = []

    try:
        while collected < num_samples:
            ret, frame = cap.read()
            if not ret:
                break

            display = cv2.flip(frame, 1)
            extraction = landmark_extractor.extract_two_hands(frame)

            status_txt = (
                f"{sign_label} ({collected}/{num_samples}) | "
                f"L:{int(extraction.left_present)} R:{int(extraction.right_present)}"
            )
            if recording:
                # Preserve exact temporal frame rhythm (zeros when paused between signs in a sentence!)
                vec = landmark_extractor.normalize_two_hands(
                    extraction.left_hand, extraction.right_hand, include_presence_mask=True
                )
                recorded_frames.append(np.asarray(vec, dtype=np.float32))
                status_txt += f" | REC {len(recorded_frames)}/{frames_per_sample}"

                if len(recorded_frames) >= frames_per_sample:
                    seq = np.stack(recorded_frames, axis=0)
                    out_path = save_sequence_sample(
                        output_dir,
                        sign_label=sign_label,
                        participant_id=participant_id,
                        spatial_seq=seq,
                        fps=20.0,
                        gloss_sequence=gloss_sequence,
                        sentence_annotation=sentence_annotation,
                        camera_angle=camera_angle,
                        lighting=lighting,
                    )
                    print(f"[+] Recorded sample {collected + 1}/{num_samples}: {out_path}")
                    collected += 1
                    recording = False
                    recorded_frames = []

            cv2.putText(display, status_txt, (16, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 180), 2)
            cv2.imshow("Sanketika ISL Two-Hand & Continuous Data Collector", display)

            key = cv2.waitKey(1) & 0xFF
            if key in (ord("q"), ord("Q")):
                break
            if key in (ord("r"), ord("R"), 32) and not recording:
                recording = True
                recorded_frames = []
    finally:
        cap.release()
        cv2.destroyAllWindows()

    print(f"Finished webcam collection: {collected} samples saved.")
    return collected


def audit_dataset(dataset_dir: str) -> Dict[str, Any]:
    """Audits dataset integrity: video counts, sentence samples, signers, angles, lighting, duplicates."""
    if not os.path.isdir(dataset_dir):
        print(f"[!] Dataset directory does not exist: {dataset_dir}")
        return {"total_videos": 0, "supported_signs": 0, "sentence_samples": 0, "classes": {}}

    class_counts: Counter = Counter()
    sentence_samples = 0
    isolated_samples = 0
    participants_per_class: Dict[str, set] = defaultdict(set)
    handedness_per_class: Dict[str, Counter] = defaultdict(Counter)
    angles_seen: Counter = Counter()
    lighting_seen: Counter = Counter()
    hashes: Dict[str, str] = {}
    duplicates: List[Tuple[str, str]] = []
    invalid_files: List[str] = []

    for root, _, files in os.walk(dataset_dir):
        for fname in sorted(files):
            if not fname.endswith(".npz"):
                continue
            fpath = os.path.join(root, fname)
            try:
                data = np.load(fpath, allow_pickle=False)
                seq = data["spatial_128"]
                sign_label = str(data["sign_label"].item())
                pid = str(data["participant_id"].item())
                htype = str(data["handedness_type"].item()) if "handedness_type" in data else "unknown"
                stype = str(data["sample_type"].item()) if "sample_type" in data else "isolated_word"
                angle = str(data["camera_angle"].item()) if "camera_angle" in data else "front"
                light = str(data["lighting"].item()) if "lighting" in data else "standard"

                if seq.ndim != 2 or seq.shape[1] != 128 or seq.shape[0] == 0:
                    invalid_files.append(fpath)
                    continue

                digest = hashlib.md5(np.round(seq, 4).tobytes()).hexdigest()
                if digest in hashes:
                    duplicates.append((fpath, hashes[digest]))
                else:
                    hashes[digest] = fpath

                if stype == "continuous_sentence":
                    sentence_samples += 1
                else:
                    isolated_samples += 1

                if "gloss_sequence" in data:
                    for g in data["gloss_sequence"].tolist():
                        class_counts[str(g)] += 1
                        participants_per_class[str(g)].add(pid)
                        handedness_per_class[str(g)][htype] += 1
                else:
                    class_counts[sign_label] += 1
                    participants_per_class[sign_label].add(pid)
                    handedness_per_class[sign_label][htype] += 1

                angles_seen[angle] += 1
                lighting_seen[light] += 1
            except Exception as exc:
                invalid_files.append(f"{fpath} ({exc})")

    total_videos = isolated_samples + sentence_samples
    print("=" * 68)
    print(f"SANKETIKA ISL DATASET AUDIT: {dataset_dir}")
    print("=" * 68)
    print(f"Total Recorded Videos    : {total_videos} (isolated={isolated_samples}, continuous_sentences={sentence_samples})")
    print(f"Supported Sign Classes   : {len(class_counts)}")
    print(f"Duplicate Sequences      : {len(duplicates)}")
    print(f"Corrupt/Invalid Files    : {len(invalid_files)}")
    if angles_seen:
        print(f"Camera Angles            : {dict(angles_seen)}")
    if lighting_seen:
        print(f"Lighting Conditions      : {dict(lighting_seen)}")

    if class_counts:
        print("\nPer-Sign Breakdown:")
        for cls_name, cnt in sorted(class_counts.items()):
            pids = sorted(participants_per_class[cls_name])
            h_dist = dict(handedness_per_class[cls_name])
            print(f"  - {cls_name:<15} | occurrences={cnt:<4} | signers={len(pids)} {pids} | handedness={h_dist}")
    else:
        print("\n[INFO] No collected .npz videos/sequences found yet. See backend/data/isl_dataset/README.md for collection instructions.")

    return {
        "total_videos": total_videos,
        "isolated_samples": isolated_samples,
        "sentence_samples": sentence_samples,
        "supported_signs": len(class_counts),
        "classes": dict(class_counts),
        "participants_per_class": {k: sorted(v) for k, v in participants_per_class.items()},
        "duplicates": len(duplicates),
        "invalid_files": len(invalid_files),
    }


def main():
    parser = argparse.ArgumentParser(description="Sanketika Real ISL Two-Hand & Sentence Dataset Collector")
    parser.add_argument("--mode", choices=["webcam", "video_dir", "audit"], default="audit")
    parser.add_argument("--dataset-dir", type=str, default=DEFAULT_DATASET_DIR)
    parser.add_argument("--input-dir", type=str, default=None, help="Root video directory for --mode video_dir")
    parser.add_argument("--sign", type=str, default="Namaste", help="Sign class label (or short sentence tag)")
    parser.add_argument("--glosses", type=str, default=None, help="Comma-separated gloss sequence for continuous sentences, e.g. 'DOCTOR,HELP'")
    parser.add_argument("--sentence", type=str, default="", help="Complete English sentence annotation")
    parser.add_argument("--participant", type=str, default="p01", help="Signer ID (e.g. p01, p02)")
    parser.add_argument("--angle", type=str, default="front", help="Camera angle metadata")
    parser.add_argument("--lighting", type=str, default="standard", help="Lighting metadata")
    parser.add_argument("--samples", type=int, default=10, help="Number of sequences to record")
    parser.add_argument("--frames", type=int, default=45, help="Frames per recorded sequence")
    args = parser.parse_args()

    if args.mode == "audit":
        audit_dataset(args.dataset_dir)
    elif args.mode == "video_dir":
        if not args.input_dir:
            print("[!] --input-dir is required for --mode video_dir")
            sys.exit(1)
        run_video_dir_import(args.input_dir, args.dataset_dir, max_frames=args.frames)
    elif args.mode == "webcam":
        gloss_list = [g.strip() for g in args.glosses.split(",")] if args.glosses else None
        run_webcam_collector(
            args.dataset_dir,
            sign_label=args.sign,
            participant_id=args.participant,
            num_samples=args.samples,
            frames_per_sample=args.frames,
            gloss_sequence=gloss_list,
            sentence_annotation=args.sentence,
            camera_angle=args.angle,
            lighting=args.lighting,
        )


if __name__ == "__main__":
    main()
