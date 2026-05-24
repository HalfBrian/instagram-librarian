# Prototype 02: Book Cover Extraction via Scene-Cut Detection

This prototype validates the **video-frame extraction** stage of the ingestion pipeline (§4 of `spec-ingestion.md`). Instead of naively sampling every N seconds, it detects scene cuts and picks the **middle frame of each stable shot** — giving a clean, centred image of each book cover.

## How It Works

```
Video (.mp4)
   │
   ▼
[Stage 1] Cut Detection
   │  Compare consecutive HSV histograms (Bhattacharyya distance)
   │  Threshold exceeded → mark cut boundary
   ▼
[Stage 2] Shot Selection
   │  Derive shot start/end from cut list
   │  Discard shots shorter than min_shot_secs (flash frames / transitions)
   │  Pick midpoint frame of each retained shot
   ▼
[Stage 3] Frame Export
   │  Seek to midpoint frame → write PNG
   ▼
[Stage 4 – optional] Gemini Vision
      Upload each PNG → prompt for title + author
      Deduplicate → write books.json
```

### Why Bhattacharyya Histogram Distance?

- Compares HSV hue-saturation distributions rather than raw pixels, so minor compression artefacts and slight camera movement don't trigger false cuts.
- Fully local — no cloud calls, no GPU required.
- Single tunable parameter: `--threshold` (default `0.35`).

---

## Prerequisites

```bash
pip install opencv-python numpy google-genai
```

`google-genai` is only needed if you use the `--gemini` flag.

---

## Usage

```bash
# Basic: detect cuts, export midpoint frames
python docs/prototypes/book_cover_extractor.py --video path/to/reel.mp4

# With Gemini Vision to get structured JSON output
python docs/prototypes/book_cover_extractor.py --video path/to/reel.mp4 --gemini

# Tune detection sensitivity (lower = more cuts detected)
python docs/prototypes/book_cover_extractor.py --video path/to/reel.mp4 --threshold 0.25

# All options
python docs/prototypes/book_cover_extractor.py \
    --video     path/to/reel.mp4 \
    --output    book_covers          \   # output folder (created next to the video)
    --threshold 0.35                 \   # Bhattacharyya cut threshold (0–1)
    --min-shot  0.5                  \   # min shot duration in seconds
    --gemini                             # enable Gemini Vision stage
```

---

## Output

### Frame PNGs (`book_covers/`)

One PNG per detected shot, named:

```
shot_000_frame_000045.png
shot_001_frame_000132.png
...
```

### `books.json` (with `--gemini`)

```json
[
  {
    "title": "The Great Alone",
    "author": "Kristin Hannah",
    "confidence": 0.97,
    "source_frame": "shot_001_frame_000132.png",
    "visible": true
  }
]
```

---

## Calibration Tips

The prototype prints Bhattacharyya distances for every detected cut:

```
cut at frame   134  (  4.47s)  dist=0.6213
cut at frame   218  (  7.27s)  dist=0.5891
```

- If you're **missing cuts** (two books merged into one shot), **lower** `--threshold` (e.g. `0.25`).
- If you're getting **too many cuts** (single cover split into multiple shots), **raise** `--threshold` (e.g. `0.45`) or increase `--min-shot`.
- A typical bookshelf Reel with clean cuts and a static camera works well at the default `0.35`.

---

## Integration Path

Once validated, this prototype feeds into the main extractor:

| Prototype Stage | Production Location |
|---|---|
| Cut detection + frame export | `src/ingestion/frame_extractor.py` |
| Gemini Vision per-frame call | `src/ingestion/extractor.py` (alongside audio) |
| `books.json` deduplication | `src/ingestion/consolidator.py` |

The per-frame Gemini results are then merged with the audio-transcript results using fuzzy matching (as specified in `spec-ingestion.md §5`).
