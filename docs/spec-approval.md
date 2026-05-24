# Technical Spec: Manual Approval Workflow

**Feature:** Approval Workflow  
**Related PRD section:** §4 Features → Approval Workflow  
**Status:** Draft

---

## Overview
Extracted book candidates are written to the `Pending` tab in Google Sheets. Human reviewers approve or reject entries by editing a `Status` dropdown. A background sync job polls the sheet, processes status changes, and moves rows to the appropriate destination tab. This is a Phase 1 mechanism; Phase 2 introduces auto-approval for high-confidence extractions.

---

## 1. Pending Entry States

```
[Extracted] → Pending → Approved → Backlog
                      → Rejected → Archived (hidden tab)
```

---

## 2. Reviewer Workflow

1. Open the shared Google Sheet.
2. Navigate to the `Pending` tab.
3. For each row:
   - **Review** title, author, and `Notes` column (look for `LOW_CONFIDENCE`, `DUPLICATE` flags).
   - **Optionally correct** `Title`, `Author`, or `Genre` directly in the cell.
   - **Change `Status`** dropdown to `Approved` or `Rejected`.
4. Save — no further action needed. The sync job handles the rest.

---

## 3. Confidence Flagging

Rows are conditionally formatted by the bot at write time (see [spec-sheets.md](spec-sheets.md)):

| Color | Confidence | Action |
|---|---|---|
| 🔴 Red | < 0.6 | Review carefully — likely OCR/transcript error |
| 🟡 Yellow | 0.6–0.79 | Spot-check title/author |
| _(none)_ | ≥ 0.8 | Usually safe to approve quickly |

Special `Notes` flags:
- `LOW_CONFIDENCE` — confidence below threshold
- `DUPLICATE` — title+author matched an existing entry
- `OCR_FAILED` — transcript-only extraction (OCR unavailable)
- `TRANSCRIPT_FAILED` — OCR-only extraction

---

## 4. Approval & Suggestions Sync Job

**Schedule:** Every 10 minutes (configurable in `Config` tab as `poll_interval_minutes`).

### Logic
```text
// 1. Process Pending Tab
read all rows from Pending tab
for each row:
    if Status == "Approved":
        enrich row with Approved By = "sync-job", Approved Date = now()
        append to Backlog tab
        delete row from Pending
        log event: BOOK_APPROVED
    elif Status == "Rejected":
        append to Rejected tab (hidden, for audit)
        delete row from Pending
        log event: BOOK_REJECTED

// 2. Process Suggested Tab
read all rows from Suggested tab
for each row:
    if Status == "Add to Backlog":
        enrich row with Approved By = "sync-job (suggested)", Approved Date = now()
        append to Backlog tab
        delete row from Suggested
        log event: SUGGESTION_ACCEPTED
    elif Status == "Dismiss":
        append to Rejected tab
        delete row from Suggested
        log event: SUGGESTION_DISMISSED
```

### Attribution
- `Approved By` is set to the sync job identifier since Google Sheets doesn't expose which user made the edit.
- Future: use Google Sheets revision history API to determine the actual editor.

---

## 5. Phase 2: Auto-Approval

Enabled when `auto_approve_threshold` in the `Config` tab is set > 0.

- During the ingestion pipeline, after a candidate is scored, if `confidence >= auto_approve_threshold`:
  - Skip writing to `Pending`.
  - Write directly to `Backlog` with `Approved By = "auto"`.
  - Log event: `BOOK_AUTO_APPROVED`.
- **Duplicate Override**: If a candidate is identified as a duplicate, it must bypass auto-approval and be written to `Pending` with the `DUPLICATE` flag, regardless of its confidence score.
- Candidates below the threshold still go to `Pending` for human review.

**Recommended threshold to start Phase 2:** 0.90.

---

## 6. Notifications
- On each sync job run that processes at least one row, post a summary to the Instagram group DM:
  ```
  ✅ 3 books approved and moved to backlog.
  ❌ 1 book rejected.
  ⏳ 2 books still pending review.
  ```
- If the `Pending` tab has been non-empty for > 48 hours without changes, post a reminder:
  ```
  📋 You have 4 books waiting for review in the Librarian sheet!
  ```

---

## Dependencies
| Dependency | Purpose |
|---|---|
| Google Sheets API | Reading `Pending`; writing `Backlog` / `Rejected` |
| Instagram DM bot | Posting approval summaries and reminders |
| APScheduler / cron | Job scheduling |
