# Library API Prototype

This prototype validates the internal Aspen Discovery JSON API used by the Sacramento Public Library. It proves we can bypass HTML parsing by using session cookies to POST to the `UserAPI` and GET from the `SearchAPI`.

## Prerequisites
- `pip install httpx`
- Valid library barcode and PIN.

## Prototype Code (`prototype_library_api.py`)

```python
import httpx
import os
import json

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
    
    # Check if login was successful (usually a 302 redirect or specific cookies set)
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
    
    # Note: Aspen APIs sometimes require auth parameters even in GET, 
    # but since we have cookies, we'll try standard GET first.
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
        print(json.dumps(holds_data, indent=2))
    except json.JSONDecodeError:
        print("Failed to parse holds JSON.")

def place_hold(client, record_id):
    print(f"\nPlacing hold for ID: {record_id}...")
    url = f"{BASE_URL}/API/UserAPI"
    data = {
        "method": "placeHold",
        "username": BARCODE,
        "password": PIN,
        "id": record_id
    }
    
    response = client.post(url, data=data)
    print("Response status:", response.status_code)
    try:
        print("Hold result:", json.dumps(response.json(), indent=2))
    except json.JSONDecodeError:
        print("Failed to parse hold response JSON.")

def run_prototype():
    if not BARCODE or not PIN:
        print("Set LIBRARY_BARCODE and LIBRARY_PIN env vars first.")
        return
        
    client = get_authenticated_client()
    
    # Test 1: List current holds
    get_holds(client)
    
    # Test 2: Search for a specific book
    record_id = search_catalog(client, "Project Hail Mary Andy Weir")
    
    # Test 3: Place a hold (Commented out to prevent accidental holds)
    if record_id:
        print(f"Ready to place hold on {record_id}. Uncomment line below to execute.")
        # place_hold(client, record_id)

if __name__ == "__main__":
    run_prototype()
```

## Running the Prototype
1. Set `LIBRARY_BARCODE` and `LIBRARY_PIN` environment variables.
2. Run `python prototype_library_api.py`.
3. Ensure it properly authenticates and returns valid JSON for your current library holds.
