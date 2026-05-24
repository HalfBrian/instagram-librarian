import cloudscraper
import xml.etree.ElementTree as ET

BASE_URL = "https://catalog.saclibrary.org"

def search_catalog_rss(query):
    print(f"\nSearching for: '{query}' via Aspen Public RSS Endpoint")
    url = f"{BASE_URL}/Search/Results"
    params = {
        "lookfor": query,
        "view": "rss"
    }
    
    scraper = cloudscraper.create_scraper()
    response = scraper.get(url, params=params)
    
    print(f"Status Code: {response.status_code}")
    
    if response.status_code != 200:
        print(f"Error: {response.text[:500]}")
        return None
        
    try:
        # Parse the XML response
        root = ET.fromstring(response.content)
        channel = root.find("channel")
        
        # Items are in <item> tags.
        items = channel.findall("item")
        
        total = len(items)
        print(f"Total Results Found in RSS Feed (Page 1): {total}")
        
        if not items:
            print("No items found.")
            return []
            
        results = []
        for i, item in enumerate(items[:3], 1):
            title = item.findtext("title", default="Unknown Title")
            link = item.findtext("link", default="")
            
            # Extract Grouped Work ID from the link: 
            # e.g., https://catalog.saclibrary.org/GroupedWork/12345
            record_id = link.split("/GroupedWork/")[-1] if "/GroupedWork/" in link else ""
            
            print(f"{i}. {title} (ID: {record_id})")
            results.append({"title": title, "id": record_id, "link": link})
            
        return results
    except Exception as e:
        print(f"Failed to parse XML response: {e}")
        print("Raw Output:")
        print(response.text[:500])
        return None

if __name__ == "__main__":
    search_catalog_rss("a bear, a fish, and a fishy wish")
