# Technical Spec: Google Sheets Storage Layer

**Feature:** Google Sheets Integration  
**Related PRD section:** §4 Features → Google Sheets Storage  
**Status:** Draft

---

## Overview
A single shared Google Spreadsheet acts as the entire data store, approval interface, backlog queue, and config surface. The backend interacts via the Google Sheets API using a service account. Users interact directly with the sheet to approve/reject candidates, add books manually, and update ratings.

---

## 1. Spreadsheet Tabs

| Tab | Purpose |
|---|---|
| `Pending` | Extracted candidates awaiting human review |
| `Backlog` | Approved books waiting to be placed on hold |
| `On Hold` | Books currently on hold at the library |
| `Received` | Books picked up; awaiting reading |
| `Read` | Books read; awaiting or completed rating |
| `Suggested` | Bot-generated recommendations for review |
| `Config` | Tunable parameters (caps, limits, thresholds) |
| `Log` | Append-only operation log |

---

## 2. Column Schemas

### `Pending` Tab
| Column | Type | Notes |
|---|---|---|
| `Title` | String | Extracted title |
| `Author` | String | May be blank |
| `Genre` | Dropdown | `Children's`, `Cookbook`, `Fantasy`, `Romance`, `Non-Fiction`, `Other` |
| `Confidence` | Float 0–1 | Extraction confidence |
| `Submitter` | String | Instagram username |
| `Source Reel URL` | URL | |
| `Date Added` | Timestamp | ISO 8601 |
| `Status` | Dropdown | `Pending` / `Approved` / `Rejected` — reviewer edits this |
| `Notes` | String | `LOW_CONFIDENCE`, `DUPLICATE`, `OCR_FAILED`, etc. |

> **Row colors:** Confidence < 0.6 → red. 0.6–0.79 → yellow. ≥ 0.8 → no highlight.

### `Backlog` Tab
All `Pending` columns, plus: `Priority` (int), `Approved By`, `Approved Date`.

### `On Hold` Tab
| Column | Notes |
|---|---|
| `Title`, `Author`, `Genre`, `Submitter` | |
| `Hold Placed Date` | |
| `Library Record ID` | e.g. `.b17654014` |
| `Library Hold (Cancel) ID` | For cancellation |
| `Hold Status` | `Waiting` / `In Transit` / `Ready for Pickup` |
| `Queue Position` | |
| `Last Synced` | Timestamp of last status check |

### `Received` / `Read` Tabs
`Title`, `Author`, `Genre`, `Submitter`, `Received Date`, `Read Date` (Read tab only), `Rating`, `Notes`.

### `Config` Tab
| Key | Example |
|---|---|
| `weekly_hold_limit` | `5` |
| `genre_cap_children` | `3` |
| `genre_cap_cookbook` | `2` |
| `genre_cap_fantasy` | `3` |
| `genre_cap_romance` | `2` |
| `auto_approve_threshold` | `0.0` (0 = disabled; Phase 2 feature) |
| `poll_interval_minutes` | `5` |

---

## 3. Google Sheets API

### Auth
- Service account with Sheets API enabled. Share sheet with service account email (Editor).
- Credentials via `GOOGLE_APPLICATION_CREDENTIALS` env var pointing to the JSON key file.

### Key Operations

**Append to Pending** (safe, non-destructive):
```python
sheet.values().append(
    spreadsheetId=SHEET_ID, range="Pending!A1",
    valueInputOption="USER_ENTERED", insertDataOption="INSERT_ROWS",
    body={"values": [row]}
).execute()
```

**Poll for approvals:**
```python
rows = sheet.values().get(spreadsheetId=SHEET_ID, range="Pending!A:Z").execute()
# Filter Status == "Approved" → move to Backlog; Status == "Rejected" → archive
```

**Conditional formatting** (set once on sheet creation via `batchUpdate`):
- `Confidence < 0.6` → background `#FF9999`
- `Confidence < 0.8` → background `#FFE599`

---

## 4. Approval Sync Job

**Schedule:** Every 10 minutes.

1. Read `Pending` tab.
2. `Approved` rows → append to `Backlog` (with approver + date) → delete from `Pending`.
3. `Rejected` rows → append to hidden `Rejected` tab → delete from `Pending`.

---

## 5. Conflict Safety
- Prefer `append` over `update` everywhere.
- For `On Hold` status updates: only write if bot's data timestamp is newer than `Last Synced` cell.
- `Log` tab is append-only and never modified.

---

## Dependencies
| Dependency | Purpose |
|---|---|
| `google-api-python-client` | Sheets API |
| `google-auth` | Service account OAuth2 |
