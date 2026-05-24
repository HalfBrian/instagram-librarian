# Technical Spec: Ingestion & Extraction Engine

**Feature:** Ingestion & Extraction  
**Related PRD section:** §4 Features → Ingestion & Extraction  
**Status:** Draft

---

## Overview
The ingestion pipeline monitors a private Instagram group DM for shared Reels, downloads each video, and extracts book candidates via two parallel methods: audio transcript NLP and video-frame OCR. Results are merged, deduplicated, scored, and written to the Google Sheets `Pending` tab.

---

## 1. Instagram DM Listener

### Approach
- The service runs a dedicated Instagram bot account.
- Uses the **Instagram Graph API** (for business/creator accounts) or an unofficial client library (e.g., `instagrapi`) to poll the group DM inbox for new messages.
- Polling interval: configurable, default 5 minutes (to stay within rate limits).
- Filters for messages containing a shared Reel (media type = `reel` or `video`).

### Bot Account Requirements
- The bot account must be added to the private group DM by a real user.
- Stores session credentials securely (env vars or `.env` file, not source control).

### Message Attribution
- Each incoming Reel is tagged with the Instagram username of the sender before processing.

---

## 2. Video Download
- Once a Reel is detected, the video URL is extracted from the message payload.
- The video is downloaded to a temporary local file for processing.
- After processing, the temp file is deleted.

---

## 3. Audio Processing & Book Extraction

### Method
1. Extract audio from the downloaded video (e.g., using `ffmpeg`).
2. Pass the audio file directly to **Gemini API** (e.g., `gemini-3.1-pro`) with an instruction to listen to the audio and extract book titles and authors as structured JSON.

### Prompt Strategy
```
Given this transcript from a book recommendation video, extract all mentioned books.
Return a JSON array: [{"title": "...", "author": "...", "confidence": 0.0-1.0}]
Only include items that appear to be book titles. If the author is not mentioned, omit it.
```

### Output
```json
[
  {"title": "The Great Alone", "author": "Kristin Hannah", "confidence": 0.95},
  {"title": "Something Wilder", "confidence": 0.72}
]
```

---

## 4. Video Frame Extraction & OCR

### Frame Sampling
- Extract one frame every N seconds (default: every 2 seconds) using `ffmpeg` or `opencv`.
- Discard duplicate/near-identical frames using perceptual hashing.

### OCR Pipeline
1. For each sampled frame, run OCR using **Google Cloud Vision API** or **Tesseract** (local fallback).
2. Pass the raw OCR text to an LLM prompt to extract book titles from the raw text (covers often have publisher names, quotes, etc. that aren't the title).
3. Optionally use a book-cover-specific model or the Google Books Vision API if accuracy is insufficient.

### Confidence Scoring
- OCR results get a lower baseline confidence (0.5–0.7) unless corroborated by the audio extraction.
- Audio extraction results get a higher baseline confidence (0.7–0.95).
- Corroborated results (title appears in both audio extraction and OCR) get confidence boosted to 0.9+.

---

## 5. Data Consolidation & Deduplication

### Within a Single Reel
- Merge audio extraction and OCR candidates by fuzzy title match (e.g., using `thefuzz` / `rapidfuzz`).
- Deduplicate: if the same title appears in both sources, merge into a single candidate and boost confidence.

### Against Existing Database
- Before writing to Sheets, query the `Pending`, `Backlog`, `On Hold`, `Received`, and `Rated` tabs for existing entries.
- If a title+author match is found (fuzzy, threshold ≥ 85%), suppress the candidate or flag it as a duplicate in the `Notes` column.

---

## 6. Output: Writing to Google Sheets `Pending` Tab

Each confirmed candidate is appended as a new row:

| Column | Value |
|---|---|
| `Title` | Extracted title |
| `Author` | Extracted author (if found) |
| `Genre` | Auto-detected (see below) |
| `Confidence` | 0.0–1.0 float |
| `Submitter` | Instagram username of sender |
| `Source Reel URL` | URL of the originating Reel |
| `Date Added` | ISO 8601 timestamp |
| `Status` | `Pending` |
| `Notes` | `LOW_CONFIDENCE` flag if < 0.6, `DUPLICATE` if matched |

### Auto Genre Detection
- Pass title + author to an LLM prompt asking to classify genre from a fixed list:
  `Children's`, `Cookbook`, `Fantasy`, `Romance`, `Non-Fiction`, `Other`
- Reviewer can override this in the sheet before approving.

---

## 7. Error Handling
- If video download fails → log error, post failure notice to Instagram DM.
- If audio extraction fails → fall back to OCR-only pipeline; flag with `AUDIO_EXTRACTION_FAILED` note.
- If OCR extraction fails → proceed with audio-only; flag with `OCR_FAILED` note.
- If both fail → discard and report to DM: `"⚠️ Could not extract books from [Reel URL]. Please add manually."`

---

## Dependencies
| Dependency | Purpose |
|---|---|
| `instagrapi` or Instagram Graph API | DM polling, Reel URL retrieval |
| `ffmpeg` | Audio extraction, frame sampling |
| Gemini API (`google-genai`) | Audio understanding, NLP entity extraction, genre classification |
| Google Cloud Vision API / Tesseract | OCR on video frames |
| `rapidfuzz` | Fuzzy title matching for deduplication |
| Google Sheets API | Writing `Pending` tab rows |
