import os
import datetime
from google.oauth2 import service_account
from googleapiclient.discovery import build
from dotenv import load_dotenv

load_dotenv()

SCOPES = ['https://www.googleapis.com/auth/spreadsheets']
SERVICE_ACCOUNT_FILE = os.getenv('GOOGLE_APPLICATION_CREDENTIALS', 'credentials.json')
SPREADSHEET_ID = os.getenv('SPREADSHEET_ID', 'YOUR_SPREADSHEET_ID_HERE')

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
    
    print(f"Appended row: {result.get('updates', {}).get('updatedRange')}")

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
        
    headers = rows[0]
    try:
        status_idx = headers.index('Status')
        title_idx = headers.index('Title')
    except ValueError:
        print("Required columns not found.")
        return
        
    for i, row in enumerate(rows[1:], start=2):
        if len(row) <= status_idx:
            continue
            
        status = row[status_idx]
        title = row[title_idx] if len(row) > title_idx else "Unknown"
        
        if status == "Approved":
            print(f"Found approved item: '{title}' at row {i}")

def run_prototype():
    if not os.path.exists(SERVICE_ACCOUNT_FILE):
        print(f"Requires {SERVICE_ACCOUNT_FILE} to run. Please provide the service account JSON key.")
        return
        
    if SPREADSHEET_ID == 'YOUR_SPREADSHEET_ID_HERE':
        print("Please set the SPREADSHEET_ID in .env first.")
        return

    sheet = get_sheets_service()
    
    append_to_pending(sheet, "The Martian", "Andy Weir", "Sci-Fi", 0.95, "@testuser")
    
    poll_approvals(sheet)

if __name__ == "__main__":
    run_prototype()
