# Technical Spec: Library Reservation System

**Feature:** Automated Library Reservation  
**Related PRD section:** §4 Features → Library Reservation  
**Status:** Draft

---

## Overview
A scheduled job reads the `Backlog` tab from Google Sheets, selects books according to weekly pacing and per-genre caps (defined in the `Config` tab), and places holds at the Sacramento Public Library using the site's internal AJAX API. A separate sync job monitors existing holds and updates book statuses when items become available.

---

## 1. Library System Details

| Property | Value |
|---|---|
| **Library** | Sacramento Public Library |
| **Catalog URL** | `https://catalog.saclibrary.org` |
| **ILS Software** | Aspen Discovery by ByWater Solutions |
| **Auth method** | Session cookies (`PHPSESSID`, `aspen_session`) |
| **Auth credentials** | Barcode + PIN (stored in env vars) |

---

## 2. Authentication

### Login Flow
```
POST https://catalog.saclibrary.org/MyAccount/Home
Content-Type: application/x-www-form-urlencoded

username={BARCODE}&password={PIN}&submitLogin=Login
```
- On success, the server sets `PHPSESSID` and `aspen_session` cookies.
- All subsequent requests must include these cookies.
- Session duration: unknown; re-login if a 302 redirect to the login page is detected.

### Credential Storage
- Store as environment variables: `LIBRARY_BARCODE`, `LIBRARY_PIN`
- Never commit to source control; use `.env` file locally, secrets manager in production.

---

## 3. API Endpoints

> All endpoints are relative to `https://catalog.saclibrary.org`. Based on our repository investigation, Aspen Discovery provides a structured, non-ajax JSON REST API. All requests to `UserAPI` are `POST` and accept basic user auth (`username` and `password`) via `application/x-www-form-urlencoded` body parameters.

### 3.1 Search Catalog
```
GET /API/SearchAPI?method=getAppSearchResults&lookfor={title+author}
```
*(Note: If `SearchAPI` requires an app token or IP whitelist, we can fallback to the `WorkAPI` or HTML parsing for searches. However, the REST endpoint is preferred).*
- Returns a JSON object with search results.
- Extract the Grouped Work `id` to use in hold requests.

### 3.2 Place Hold
```
POST /API/UserAPI?method=placeHold
Content-Type: application/x-www-form-urlencoded

username={BARCODE}&password={PIN}&id={grouped_work_id}
```
- Completely bypasses the complex HTML form submission.
- Returns a clean JSON response indicating `success`.

### 3.3 List Current Holds
```
POST /API/UserAPI?method=getPatronHolds
Content-Type: application/x-www-form-urlencoded

username={BARCODE}&password={PIN}
```
- Returns **clean JSON** instead of an HTML snippet!
- The response object separates holds into `available` (ready for pickup) and `unavailable` arrays.
- You can also use `getPatronHoldsOverDrive` for digital items.

### 3.4 List Checkouts
```
POST /API/UserAPI?method=getPatronCheckouts
Content-Type: application/x-www-form-urlencoded

username={BARCODE}&password={PIN}
```
- Returns clean JSON representing all currently checked-out items.

### 3.5 Cancel Hold
```
POST /API/UserAPI?method=cancelHold
Content-Type: application/x-www-form-urlencoded

username={BARCODE}&password={PIN}&holdId={hold_id}
```

### 3.6 Account Summary / Profile
```
POST /API/UserAPI?method=getPatronProfile
Content-Type: application/x-www-form-urlencoded

username={BARCODE}&password={PIN}
```
- Use to retrieve account details and ensure the user doesn't exceed hold limits.

---

## 4. Weekly Hold Scheduling

### Config Tab Parameters (read from Google Sheets)
| Config Key | Example Value | Description |
|---|---|---|
| `weekly_hold_limit` | `5` | Max total holds to place per week |
| `genre_cap_children` | `3` | Max children's books per week |
| `genre_cap_cookbook` | `2` | Max cookbooks per week |
| `genre_cap_fantasy` | `3` | Max fantasy per week |
| `genre_cap_romance` | `2` | Max romance per week |

### Scheduling Logic
1. Run weekly (e.g., Monday 8am via cron / scheduled task).
2. Call account summary → check current hold count.
3. Read `Config` tab caps.
4. Read `Backlog` tab → group by genre, sort by `Date Added` (FIFO).
5. For each genre slot available (up to weekly cap), pick the oldest backlog entry.
6. Search the catalog for each selected book → resolve `record_id`.
7. Place hold → on success, move row from `Backlog` to `On Hold` tab in Sheets.
8. Log all actions and post a weekly summary to the Instagram group DM.

---

## 5. Hold Status Sync

### Schedule
- Run daily (e.g., 7am via cron).
- Call `getPatronHolds` (JSON API) → update each matching row in the `On Hold` tab.
- If status is `Ready for Pickup` → update `Status` column to `Available`, post DM notification:  
  `"📚 [Title] is ready for pickup!"`
- If a hold disappears from the list:
  - Call `getPatronCheckouts` (JSON API).
  - If the item is in the checkouts list → update status to `Received`.
  - If the item is NOT in the checkouts list → update status to `Hold Expired` and notify DM.

---

## 6. JSON Parsing Notes
- By using the newly discovered `UserAPI` and `SearchAPI` endpoints, **HTML scraping is no longer necessary!**
- All endpoints return standard JSON objects with a `result` property containing `success` boolean and the requested data.
- The Grouped Work ID can be used directly for searching, holding, and retrieving statuses.

---

## 7. Error Handling
| Error | Action |
|---|---|
| Auth failure / session expired | Re-login and retry once; alert DM if second failure |
| Book not found in catalog | Mark row `NOT_FOUND` in Sheets; skip for this week |
| Hold already placed | Mark `DUPLICATE_HOLD` in Sheets; skip |
| Hold limit reached on library side | Stop placing holds; log and alert DM |
| Network timeout | Retry with exponential backoff (3 attempts); alert if all fail |

---

## Dependencies
| Dependency | Purpose |
|---|---|
| `httpx` or `requests` (Python) | Making JSON REST API calls |
| `rapidfuzz` | Fuzzy matching search results to target title/author |
| Google Sheets API | Reading Backlog/Config; writing On Hold status |
| Cron / APScheduler | Job scheduling |
