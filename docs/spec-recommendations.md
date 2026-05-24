# Technical Spec: Ratings & Recommendation Engine

**Feature:** Ratings & Recommendations  
**Related PRD section:** §4 Features → Ratings & Recommendations  
**Status:** Draft

---

## Overview
After users read a book and log a rating in Google Sheets, the recommendation engine uses an external book metadata API to find similar titles (by author, illustrator, or theme) and adds them to the `Suggested` tab for human review. This keeps the backlog topped up with curated, taste-matched books.

---

## 1. Rating Input

Users rate books directly in the `Read` tab of Google Sheets:

| Column | Notes |
|---|---|
| `Rating` | Integer 1–5 |
| `Notes` | Free-text (optional) |

A background sync job watches for rows in `Read` that have a new rating and haven't yet been processed for recommendations (`Recommendations Generated` flag = blank).

---

## 2. External Metadata API

### Primary: Open Library API
- **Free, no API key required.**
- Search: `GET https://openlibrary.org/search.json?title={title}&author={author}`
- Book detail: `GET https://openlibrary.org/works/{work_id}.json`
- Author detail: `GET https://openlibrary.org/authors/{author_id}.json`
- Returns: subjects/themes, author works list, edition details.

### Secondary: Google Books API
- Requires API key (free tier: 1000 req/day).
- `GET https://www.googleapis.com/books/v1/volumes?q=intitle:{title}+inauthor:{author}&key={API_KEY}`
- Returns: categories, description, author info, related ISBNs.

### Strategy
- Try Open Library first. Fall back to Google Books if Open Library returns no usable metadata.

---

## 3. Similarity Matching Logic

For each newly-rated book (rating ≥ 3 stars):

1. **Fetch book metadata** from Open Library/Google Books.
2. **Extract signals:**
   - Author name(s)
   - Illustrator (for children's books)
   - Subject tags / genres
3. **Generate candidates via:**
   - **By author:** Fetch all other works by the same author from Open Library.
   - **By illustrator:** Same, if illustrator is known.
   - **By subject:** Search Open Library for books with overlapping subject tags.
4. **Filter candidates:**
   - Exclude books already in `Pending`, `Backlog`, `On Hold`, `Received`, or `Read` tabs.
   - Exclude genres the user never rates above 2 stars (learned over time).
5. **Score candidates** by number of overlapping signals (author match = 3pts, illustrator = 2pts, subject overlap = 1pt each).
6. **Append top N** (configurable, default 5) to the `Suggested` tab for human review.

---

## 4. Output: `Suggested` Tab

| Column | Notes |
|---|---|
| `Title` | Suggested title |
| `Author` | |
| `Genre` | |
| `Source Book` | The rated book that triggered this suggestion |
| `Similarity Reason` | e.g. `Same author`, `Subject: cozy mystery` |
| `Score` | Similarity score |
| `Date Suggested` | |
| `Status` | `Review` / `Add to Backlog` / `Dismiss` — user edits this |

Users change `Status` to `Add to Backlog` or `Dismiss`. The unified Approval & Suggestions Sync Job (detailed in `spec-approval.md`) monitors this tab and automatically moves the book into the main queue or archives it.

---

## 5. Sync Job

**Schedule:** Daily (e.g., 9am).

1. Read `Read` tab for rows with a rating and no `Recommendations Generated` flag.
2. For each, run the similarity matching pipeline.
3. Append results to `Suggested` tab.
4. Mark the source row with `Recommendations Generated = true`.

---

## 6. Phase 2 Ideas (Not in Scope Now)
- Weighted preference model built from rating history.
- Goodreads integration if an API becomes available.

---

## Dependencies
| Dependency | Purpose |
|---|---|
| Open Library API | Book metadata, author works, subjects |
| Google Books API | Fallback metadata source |
| `httpx` / `requests` | API calls |
| Google Sheets API | Reading `Read` tab; writing `Suggested` tab |
