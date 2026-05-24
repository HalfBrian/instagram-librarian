# Product Requirements Document: Instagram Librarian

## 1. Overview
The "Instagram Librarian" is an automated service that extracts book recommendations from Instagram Reels, manages a centralized shared reading list, and paces library holds. Users share Reels into a private Instagram group DM (which includes a dedicated bot account). To trigger processing, a user reacts to the shared Reel with a 📖 emoji. The bot then extracts book candidates, sends one message per book back into the thread for thumbs-up/down approval, and stores approved books in Google Sheets. The bot automatically places holds at the Sacramento Public Library on a paced weekly schedule.

## 2. Goals & Objectives
*   **Automate Discovery:** Seamlessly translate Instagram Reel recommendations into an actionable shared reading list without manual data entry.
*   **Paced Reading:** Prevent an overwhelming hold queue by reserving a controlled number of books per week, with per-genre caps.
*   **Quality Gate:** A manual approval step ensures only wanted books enter the reservation queue (with a path to eventual automation).
*   **Smart Curation:** Surface similar books based on user ratings and book metadata to keep the backlog healthy.
*   **Manage Queue Externally:** Maintain a backlog larger than the library's hold limit by queuing books locally and dripping holds in over time.

## 3. Architectural Decisions

| Decision | Choice | Notes |
|---|---|---|
| **Ingestion channel** | Instagram private group DM | Bot has its own Instagram account; users share Reels into the group |
| **List ownership** | Shared, with per-entry attribution | Each book records which user submitted it |
| **Approval workflow** | DM emoji reactions (Phase 1), automated later (Phase 2) | 📖 reaction triggers extraction; bot replies with one message per book; 👍 approves into Sheets, 👎 discards |
| **Storage & UI** | Google Sheets as a "fake database" | Single source of truth for backlog, status, ratings, and config |
| **Library integration** | Sacramento Public Library (`catalog.saclibrary.org`) via internal AJAX API | Session-based auth; no Playwright required for core flows |

## 4. Features

| Feature | User-Facing Description | Technical Spec |
|---|---|---|
| **Ingestion & Extraction** | User reacts to a Reel with 📖 to trigger extraction. Bot replies with one message per book found for approval | [spec-ingestion.md](docs/spec-ingestion.md) |
| **Approval Workflow** | Users react 👍 to approve a book into Sheets or 👎 to discard it — all within the DM thread | [spec-approval.md](docs/spec-approval.md) |
| **Google Sheets Storage** | Single spreadsheet acts as backlog, status tracker, and config | [spec-sheets.md](docs/spec-sheets.md) |
| **Library Reservation** | Scheduled job places holds at the library using the site's API | [spec-library-api.md](docs/spec-library-api.md) |
| **Ratings & Recommendations** | Users rate completed books; system suggests similar titles | [spec-recommendations.md](docs/spec-recommendations.md) |

## 5. User Stories

### Ingestion & Extraction
*   **As a user**, I want to share an Instagram Reel into our group DM and react with 📖 to signal the bot to process it for book recommendations.
*   **As a user**, I want the system to parse the audio to identify book titles, so I don't have to write them down manually.
*   **As a user**, I want the bot to reply with one message per extracted book so I can approve or discard individually.
*   **As a user**, I want each extracted book to show who submitted it so we know the source.

### Approval & List Management
*   **As a user**, I want to 👍 a book message in the DM to approve it into the reading queue.
*   **As a user**, I want to 👎 a book message in the DM to discard it.
*   **As a user**, I want low-confidence extractions flagged for extra attention so I catch audio parsing errors.
*   **As a user**, I want to manually add a book to the backlog outside of Instagram when I discover one elsewhere.
*   **As a user**, I want to see a book's full lifecycle status (pending, backlog, on hold, received, read) in one place.

### Paced Reservations
*   **As a reader**, I want the service to automatically place a set number of holds per week so I have a steady but manageable stream of books.
*   **As a reader**, I want to configure per-genre weekly maximums (e.g., ≤ 2 cookbooks/week) so I don't end up with a lopsided stack.
*   **As a reader**, I want the system to maintain a backlog larger than the library's hold limit and drip holds in over time.

### Ratings & Recommendations
*   **As a user**, I want to rate books I've finished so the system builds a picture of my taste.
*   **As a user**, I want the system to suggest books similar to ones I've rated highly, so the backlog stays fresh.

## 6. Non-Functional Requirements
*   **Credentials Security:** Library barcode/PIN and Google service account credentials must be stored securely (environment variables / secrets file), never committed to source control.
*   **Instagram ToS Awareness:** The bot must behave within Instagram's rate limits to reduce ban risk.
*   **Resilience:** API and automation errors must surface to users via the Instagram group DM.
*   **Observability:** Failed extractions, API errors, and skipped holds must be logged.
*   **Sheets Conflict Safety:** Write operations to Google Sheets must use append-only patterns to avoid overwriting user edits.

## 7. Out of Scope (For Now)
*   Replacing manual shelf browsing.
*   Purchasing books — library holds only.
*   Per-user separate reservation queues.
*   A dedicated web or mobile UI.
