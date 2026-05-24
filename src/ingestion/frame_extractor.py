import cv2
import numpy as np
import os
from pathlib import Path
from typing import NamedTuple

class Shot(NamedTuple):
    index: int
    start_frame: int
    end_frame: int
    mid_frame: int
    start_sec: float
    end_sec: float
    mid_sec: float

def _frame_to_hist(frame: np.ndarray) -> np.ndarray:
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist(
        [hsv], [0, 1], None, [50, 60], [0, 180, 0, 256]
    )
    cv2.normalize(hist, hist, alpha=1.0, norm_type=cv2.NORM_L1)
    return hist

def detect_cuts(video_path: str, threshold: float = 0.35) -> tuple[list[int], float, int]:
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video_path}")

    fps: float = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total: int = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    cuts: list[int] = []
    prev_hist: np.ndarray | None = None
    frame_idx = 0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        hist = _frame_to_hist(frame)

        if prev_hist is not None:
            dist = cv2.compareHist(prev_hist, hist, cv2.HISTCMP_BHATTACHARYYA)
            if dist > threshold:
                cuts.append(frame_idx - 1)

        prev_hist = hist
        frame_idx += 1

    cap.release()

    last = frame_idx - 1
    if not cuts or cuts[-1] < last:
        cuts.append(last)

    return cuts, fps, total

def build_shots(cuts: list[int], fps: float, total_frames: int, min_shot_secs: float = 0.5) -> list[Shot]:
    boundaries = [0] + [c + 1 for c in cuts]
    shots: list[Shot] = []
    shot_idx = 0

    for i in range(len(boundaries) - 1):
        start = boundaries[i]
        end = min(boundaries[i + 1] - 1, total_frames - 1)
        duration_secs = (end - start + 1) / fps

        if duration_secs < min_shot_secs:
            shot_idx += 1
            continue

        mid = (start + end) // 2
        shots.append(Shot(
            index=shot_idx,
            start_frame=start,
            end_frame=end,
            mid_frame=mid,
            start_sec=start / fps,
            end_sec=end / fps,
            mid_sec=mid / fps,
        ))
        shot_idx += 1

    return shots

def export_frames(video_path: str, output_dir: str = "temp_frames", threshold: float = 0.35, min_shot: float = 0.5) -> list[str]:
    """
    Detects scene cuts, picks the middle frame of each shot, and exports them.
    Returns a list of file paths to the exported frames.
    """
    if not os.path.isfile(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")

    print(f"  [FRAMES] Analyzing {video_path} for cuts...")
    cuts, fps, total_frames = detect_cuts(video_path, threshold)
    shots = build_shots(cuts, fps, total_frames, min_shot_secs=min_shot)

    if not shots:
        print("  [FRAMES] No shots found.")
        return []

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    written: list[str] = []

    for shot in shots:
        cap.set(cv2.CAP_PROP_POS_FRAMES, shot.mid_frame)
        ret, frame = cap.read()
        if not ret:
            continue

        filename = out_path / f"shot_{shot.index:03d}_frame_{shot.mid_frame:06d}.png"
        cv2.imwrite(str(filename), frame)
        written.append(str(filename))

    cap.release()
    print(f"  [FRAMES] Exported {len(written)} frame(s) to {output_dir}/")
    return written
