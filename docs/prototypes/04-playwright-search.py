import asyncio
from playwright.async_api import async_playwright
import urllib.parse

BASE_URL = "https://catalog.saclibrary.org"

async def run_search(query):
    print(f"Launching Playwright to search for: '{query}'")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        # Setup context to look like a real browser
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={'width': 1920, 'height': 1080}
        )
        page = await context.new_page()
        
        # Navigate to the HTML search results
        # We use HTML instead of RSS to be more "browser-like", as Cloudflare
        # might be more suspicious of a browser directly hitting an RSS feed.
        encoded_query = urllib.parse.quote_plus(query)
        url = f"{BASE_URL}/Search/Results?lookfor={encoded_query}"
        print(f"Navigating to {url}...")
        
        await page.goto(url, wait_until="domcontentloaded")
        
        # Wait for the results to load.
        # Aspen Discovery typically has a "result" class for each item.
        try:
            # We wait for either a search result or the "no results" message
            await page.wait_for_selector(".result, .main-content", timeout=15000)
            print("Successfully bypassed Cloudflare and loaded results!")
        except Exception as e:
            print("Timeout waiting for results. We might be stuck on a Cloudflare challenge.")
            content = await page.content()
            print("Page title:", await page.title())
            await browser.close()
            return

        # Check if there are results
        results = await page.locator(".result").all()
        print(f"\nTotal Results Found on Page 1: {len(results)}")
        
        for i, result_loc in enumerate(results[:3], 1):
            title_loc = result_loc.locator(".result-title")
            title = await title_loc.inner_text() if await title_loc.count() > 0 else "Unknown"
            
            href = await title_loc.get_attribute("href") if await title_loc.count() > 0 else ""
            record_id = href.split("/GroupedWork/")[-1].split("/")[0].split("?")[0] if "/GroupedWork/" in href else ""
            
            print(f"{i}. {title.strip()} (ID: {record_id})")
            
        await browser.close()

if __name__ == "__main__":
    asyncio.run(run_search("Project Hail Mary Andy Weir"))
