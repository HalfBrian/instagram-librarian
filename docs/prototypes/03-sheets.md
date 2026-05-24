# Google Sheets Sync Prototype

This prototype validates appending new data and polling the Google Sheets database using the Google Sheets API. It demonstrates how to safely interact with a shared spreadsheet without overwriting user changes.

## Prerequisites
- `pip install google-api-python-client google-auth`
- A Google Cloud Project with the Sheets API enabled.
- A Service Account JSON key (`credentials.json`).
- A target Google Sheet ID.
- The service account email must be added as an Editor to the Google Sheet.

## Prototype Code (`prototype_sheets_sync.py`)

```python
import os
import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SERVICE_ACCOUNT_FILE = 'credentials.json'
SPREADSHEET_ID = 'YOUR_SPREADSHEET_ID_HERE' # Replace with actual ID

def get_sheets_service():
    creds = service_account.Credentials.from_service_account_file(
            SERVICE_ACCOUNT_FILE, scopes=SCOPES)
    service = build('sheets', 'v4', credentials=creds)
    return service.spreadsheets()

def append_to_pending(sheet, title, author, genre, confidence, submitter):
    print(f"Appending '{title}' to Pending tab...")
    
    now = datetime.datetime.utcnow().isoformat() + "Z"
    row = [
        title, 
        author, 
        genre, 
        confidence, 
        submitter, 
        "https://instagram.com/reel/sample", 
        now, 
        "Pending", 
        "Prototype Test"
    ]
    
    body = {"values": [row]}
    
    result = sheet.values().append(
        spreadsheetId=SPREADSHEET_ID, 
        range="Pending!A1",
        valueInputOption="USER_ENTERED", 
        insertDataOption="INSERT_ROWS",
        body=body
    ).execute()
    
    print(f"Appended row: {result.get('updates').get('updatedRange')}")

def poll_approvals(sheet):
    print("\nPolling 'Pending' tab for approved items...")
    
    result = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID, 
        range="Pending!A:I"
    ).execute()
    
    rows = result.get('values', [])
    if not rows:
        print("No data found.")
        return
        
    # Assuming Header is row 0
    headers = rows[0]
    try:
        status_idx = headers.index('Status')
        title_idx = headers.index('Title')
    except ValueError:
        print("Required columns not found.")
        return
        
    for i, row in enumerate(rows[1:], start=2): # +2 because 0-indexed and header
        # Pad row if missing columns
        if len(row) <= status_idx:
            continue
            
        status = row[status_idx]
        title = row[title_idx] if len(row) > title_idx else "Unknown"
        
        if status == "Approved":
            print(f"Found approved item: '{title}' at row {i}")
            # In a real system, we'd append this to Backlog and clear the row from Pending

def run_prototype():
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        print("Requires credentials.json to run.")
        return
        
    if SPREADSHEET_ID == 'YOUR_SPREADSHEET_ID_HERE':
        print("Please set the SPREADSHEET_ID first.")
        return

    sheet = get_sheets_service()
    
    # Test 1: Append a test row
    append_to_pending(sheet, "The Martian", "Andy Weir", "Sci-Fi", 0.95, "@testuser")
    
    # Test 2: Poll for approvals
    poll_approvals(sheet)

if __name__ == "__main__":
    run_prototype()
```

## Running the Prototype
1. Create a Google Sheet and name the first tab `Pending`.
2. Create header columns: `Title`, `Author`, `Genre`, `Confidence`, `Submitter`, `Source Reel URL`, `Date Added`, `Status`, `Notes`.
3. Share the sheet with your Google Cloud Service Account email.
4. Run `python prototype_sheets_sync.py`.
5. Observe the new row appended. Manually change "Pending" to "Approved" and run it again to see the polling catch the approval.
