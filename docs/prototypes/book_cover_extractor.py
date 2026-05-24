"""
book_cover_extractor.py
-----------------------
Prototype: extract book-cover frames from a video by detecting scene cuts and
sampling the middle frame of each stable "shot".

Stages
------
1. Cut detection   – compare consecutive frame HSV histograms using
                     Bhattacharyya distance (OpenCV, fully local).
2. Shot selection  – derive shot boundaries from cut list; pick midpoint frame.
3. Frame export    – write each midpoint frame as a PNG.
4. Gemini Vision   – (optional, --gemini flag) pass each PNG to Gemini 2.5 Pro
                     and output a structured books.json.

Usage
-----
    python book_cover_extractor.py --video path/to/reel.mp4

    # With all options:
    python book_cover_extractor.py \
        --video     path/to/reel.mp4 \
        --output    book_covers       \
        --threshold 0.35              \
        --min-shot  0.5               \
        --gemini

Dependencies
------------
    pip install opencv-python numpy google-genai python-dotenv
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import NamedTuple

import cv2
import numpy as np
from dotenv import load_dotenv


# ---------------------------------------------------------------------------
# Data types
# ---------------------------------------------------------------------------

class Shot(NamedTuple):
    index: int          # Shot number (0-based)
    start_frame: int    # Inclusive
    end_frame: int      # Inclusive
    mid_frame: int      # Frame we'll export
    start_sec: float
    end_sec: float
    mid_sec: float


# ---------------------------------------------------------------------------
# Stage 1 — Cut detection
# ---------------------------------------------------------------------------

def _frame_to_hist(frame: np.ndarray) -> np.ndarray:
    """Convert a BGR frame to a normalised 2-D HSV hue-saturation histogram."""
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist(
        [hsv], [0, 1],      # H and S channels
        None,
        [50, 60],           # bins
        [0, 180, 0, 256],   # H in [0,180], S in [0,256]
    )
    cv2.normalize(hist, hist, alpha=1.0, norm_type=cv2.NORM_L1)
    return hist


def detect_cuts(
    video_path: str,
    threshold: float = 0.35,
    verbose: bool = True,
) -> tuple[list[int], float]:
    """
    Walk through every frame and flag cuts where the Bhattacharyya distance
    between consecutive histograms exceeds *threshold*.

    Returns
    -------
    cuts       : list of frame indices *after* which a cut occurs (i.e. the
                 last frame of the outgoing shot).
    fps        : frames-per-second of the video.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        sys.exit(f"[ERROR] Cannot open video: {video_path}")

    fps: float = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total: int = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    print(f"[INFO] Video: {total} frames @ {fps:.2f} fps  ({total/fps:.1f} s)")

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
                cuts.append(frame_idx - 1)   # end of the outgoing shot
                if verbose:
                    print(f"  cut at frame {frame_idx-1:>5}  ({(frame_idx-1)/fps:6.2f}s)"
                          f"  dist={dist:.4f}")

        prev_hist = hist
        frame_idx += 1

    cap.release()

    # Add a synthetic cut at the very last frame so the final shot is included
    last = frame_idx - 1
    if not cuts or cuts[-1] < last:
        cuts.append(last)

    print(f"[INFO] {len(cuts)} shot boundaries detected (threshold={threshold})")
    return cuts, fps, total


# ---------------------------------------------------------------------------
# Stage 2 — Shot boundaries & middle-frame selection
# ---------------------------------------------------------------------------

def build_shots(
    cuts: list[int],
    fps: float,
    total_frames: int,
    min_shot_secs: float = 0.5,
) -> list[Shot]:
    """
    Turn a list of cut-frame indices into Shot objects, filtering out shots
    that are shorter than *min_shot_secs* (flash frames / transitions).
    """
    # Boundary list: [0, cut0+1, cut1+1, ..., total_frames-1]
    boundaries = [0] + [c + 1 for c in cuts]

    shots: list[Shot] = []
    shot_idx = 0

    for i in range(len(boundaries) - 1):
        start = boundaries[i]
        end = min(boundaries[i + 1] - 1, total_frames - 1)
        duration_secs = (end - start + 1) / fps

        if duration_secs < min_shot_secs:
            print(f"  [SKIP] shot {shot_idx}: frames {start}–{end}"
                  f"  ({duration_secs:.2f}s < min {min_shot_secs}s)")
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

    print(f"[INFO] {len(shots)} shots retained after filtering")
    return shots


# ---------------------------------------------------------------------------
# Stage 3 — Frame export
# ---------------------------------------------------------------------------

def export_frames(
    video_path: str,
    shots: list[Shot],
    output_dir: str,
) -> list[Path]:
    """
    Seek to the midpoint frame of each shot and save it as a PNG.
    Returns a list of written file paths.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(video_path)
    written: list[Path] = []

    for shot in shots:
        cap.set(cv2.CAP_PROP_POS_FRAMES, shot.mid_frame)
        ret, frame = cap.read()
        if not ret:
            print(f"  [WARN] Could not read frame {shot.mid_frame} for shot {shot.index}")
            continue

        filename = out_path / f"shot_{shot.index:03d}_frame_{shot.mid_frame:06d}.png"
        cv2.imwrite(str(filename), frame)
        written.append(filename)
        print(f"  [EXPORT] {filename.name}  (shot {shot.index},"
              f" mid={shot.mid_sec:.2f}s,"
              f" range={shot.start_sec:.2f}s–{shot.end_sec:.2f}s)")

    cap.release()
    print(f"[INFO] {len(written)} frames exported to '{output_dir}/'")
    return written


# ---------------------------------------------------------------------------
# Stage 4 — Gemini Vision (optional)
# ---------------------------------------------------------------------------

def extract_books_with_gemini(image_paths: list[Path]) -> list[dict]:
    """
    Upload each exported frame to Gemini and ask it to identify the book cover.
    Returns a merged list of book candidates across all frames.
    """
    try:
        from google import genai
        from google.genai import types
    except ImportError:
        sys.exit("[ERROR] google-genai not installed. Run: pip install google-genai")

    client = genai.Client()
    all_books: list[dict] = []

    prompt = (
        "This image is a frame from an Instagram Reel showing a book cover. "
        "If you can see a book cover, extract the title and author. "
        "Return a JSON object: "
        '{"title": "...", "author": "...", "confidence": 0.0-1.0, "visible": true}. '
        "If no book cover is clearly visible, return: "
        '{"visible": false}.'
    )

    for img_path in image_paths:
        print(f"  [GEMINI] Analysing {img_path.name} ...")
        image_file = client.files.upload(file=str(img_path))

        try:
            response = client.models.generate_content(
                model="gemini-2.5-pro",
                contents=[prompt, image_file],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            )
            result = json.loads(response.text)
            if result.get("visible", True):
                result["source_frame"] = img_path.name
                all_books.append(result)
                print(f"    → {result.get('title', '?')} by {result.get('author', '?')}"
                      f"  (conf={result.get('confidence', '?')})")
            else:
                print(f"    → no book cover visible")
        except Exception as exc:
            print(f"    [WARN] Gemini error for {img_path.name}: {exc}")
        finally:
            client.files.delete(name=image_file.name)

    # Deduplicate by title (keep highest confidence)
    seen: dict[str, dict] = {}
    for book in all_books:
        title = (book.get("title") or "").lower().strip()
        if not title:
            continue
        if title not in seen or book.get("confidence", 0) > seen[title].get("confidence", 0):
            seen[title] = book

    deduped = list(seen.values())
    print(f"[INFO] Gemini extracted {len(deduped)} unique book(s)")
    return deduped


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Extract book-cover frames from a video via scene-cut detection.",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    p.add_argument("--video",     required=True, help="Path to input video (.mp4)")
    p.add_argument("--output",    default="book_covers",
                   help="Output directory for extracted PNGs")
    p.add_argument("--threshold", type=float, default=0.35,
                   help="Bhattacharyya distance threshold for cut detection (0–1)")
    p.add_argument("--min-shot",  type=float, default=0.5, dest="min_shot",
                   help="Minimum shot duration in seconds (shorter shots are skipped)")
    p.add_argument("--gemini",    action="store_true",
                   help="Run Gemini Vision extraction on exported frames")
    p.add_argument("--quiet",     action="store_true",
                   help="Suppress per-frame cut messages")
    return p.parse_args()


def main() -> None:
    load_dotenv()
    args = parse_args()

    if not os.path.isfile(args.video):
        sys.exit(f"[ERROR] Video file not found: {args.video}")

    print("\n=== Stage 1: Cut Detection ===")
    cuts, fps, total_frames = detect_cuts(
        args.video, threshold=args.threshold, verbose=not args.quiet
    )

    print("\n=== Stage 2: Shot Selection ===")
    shots = build_shots(cuts, fps, total_frames, min_shot_secs=args.min_shot)

    if not shots:
        print("[WARN] No shots found. Try lowering --threshold or --min-shot.")
        return

    print("\n=== Stage 3: Frame Export ===")
    # Place output relative to the video file's directory for convenience
    video_dir = Path(args.video).parent
    output_dir = str(video_dir / args.output)
    exported = export_frames(args.video, shots, output_dir)

    if args.gemini:
        print("\n=== Stage 4: Gemini Vision Extraction ===")
        books = extract_books_with_gemini(exported)

        books_json = video_dir / args.output / "books.json"
        books_json.write_text(json.dumps(books, indent=2, ensure_ascii=False))
        print(f"\n[INFO] Saved {len(books)} book(s) to {books_json}")

        print("\n--- Extracted Books ---")
        for b in books:
            print(f"  • {b.get('title', 'Unknown')} — {b.get('author', 'Unknown')}"
                  f"  (conf={b.get('confidence', '?')}, frame={b.get('source_frame', '?')})")
    else:
        print("\n[INFO] Gemini extraction skipped (pass --gemini to enable).")
        print(f"[INFO] Inspect '{output_dir}/' and re-run with --gemini when ready.")

    print("\nDone.")


if __name__ == "__main__":
    main()
