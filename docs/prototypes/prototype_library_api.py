import httpx
import os
import json
from dotenv import load_dotenv

# Load env variables if .env exists
load_dotenv()

BASE_URL = "https://catalog.saclibrary.org"
BARCODE = os.getenv("LIBRARY_BARCODE")
PIN = os.getenv("LIBRARY_PIN")

def get_authenticated_client():
    client = httpx.Client()
    
    # Login to obtain PHPSESSID and aspen_session
    login_data = {
        "username": BARCODE,
        "password": PIN,
        "submitLogin": "Login"
    }
    
    print("Logging in...")
    response = client.post(f"{BASE_URL}/MyAccount/Home", data=login_data)
    
    # Check if login was successful
    if "aspen_session" not in client.cookies:
        print("Warning: aspen_session cookie not found. Login may have failed.")
    else:
        print("Login successful.")
        
    return client

def search_catalog(client, query):
    print(f"\nSearching for: {query}")
    url = f"{BASE_URL}/API/SearchAPI"
    params = {
        "method": "getAppSearchResults",
        "lookfor": query
    }
    
    response = client.get(url, params=params)
    try:
        data = response.json()
        results = data.get("result", {}).get("results", [])
        for item in results[:3]:
            print(f"- {item.get('title')} (ID: {item.get('id')})")
        return results[0]['id'] if results else None
    except json.JSONDecodeError:
        print("Search failed to return JSON. Falling back to WorkAPI or HTML parsing may be needed.")
        return None

def get_holds(client):
    print("\nFetching current holds...")
    url = f"{BASE_URL}/API/UserAPI"
    data = {
        "method": "getPatronHolds",
        "username": BARCODE,
        "password": PIN
    }
    
    response = client.post(url, data=data)
    try:
        holds_data = response.json()
        print("Holds:")
        # Just print summary to keep output manageable
        if "result" in holds_data and "holds" in holds_data["result"]:
            holds = holds_data["result"]["holds"]
            print(f"Total holds found: {len(holds)}")
            for h in holds[:3]:
                print(f" - {h.get('title', 'Unknown')} (Status: {h.get('status', 'Unknown')})")
        else:
            print(json.dumps(holds_data, indent=2))
    except json.JSONDecodeError:
        print("Failed to parse holds JSON.")

def run_prototype():
    if not BARCODE or not PIN:
        print("Set LIBRARY_BARCODE and LIBRARY_PIN env vars (or create a .env file) first.")
        return
        
    client = get_authenticated_client()
    
    get_holds(client)
    
    record_id = search_catalog(client, "Project Hail Mary Andy Weir")
    
    if record_id:
        print(f"Ready to place hold on {record_id}.")

if __name__ == "__main__":
    run_prototype()
