import os
import re
import requests
import json
import difflib
from dotenv import load_dotenv

load_dotenv()
api_key = os.environ.get('HARDCOVER_API_KEY')
HEADERS = {'Authorization': f'Bearer {api_key}', 'Content-Type': 'application/json'}
API_URL = 'https://api.hardcover.app/v1/graphql'

INPUT_TEXT = """
📖 I found these books:

1. and a fishy wish by Daniel Bernstrom, Brandon James Scott (conf: 100%)
2. HANK and FRANK by MAUDIE POWELL-TUCK, DUNCAN BEEDIE (conf: 100%)
3. THIS IS NOT A DINOSAUR by BARRY TIMMS, GED ADAMS (conf: 100%)
4. If I had a by GABBY DAWNAY, ALEX BARROW (conf: 90%)
5. NO, I'm a... SHARK! (conf: 100%)
6. DRAGONS ARE THE WORST! by ALEX WILLAN (conf: 100%)
7. IF I had a dragon by GABBY DAWNAY ALEX BARROW (conf: 100%)
8. a bear, a man, and a donut van (conf: 100%)
9. MERMAIDS ARE THE (conf: 80%)
10. THIS IS NOT (conf: 80%)
11. IF I had a Crocodile by GABBY DAWNAY ALEX BARROW (conf: 100%)
12. HANK MEETS FRANK by MAUDIE POWELL-TUCK DUNCAN BEEDIE (conf: 100%)
13. HANK GOES HONK by MAUDIE POWELL-TUCK DUNCAN BEEDIE (conf: 100%)
14. a bear, a fish, and a fishy wish by Daniel Bernstrom, Brandon James Scott (conf: 100%)
15. MERMAIDS ARE THE WORST! by ALEX WILLAN (conf: 100%)
16. THIS IS NOT A DINOSAUR! by BARRY TIMMS GED ADAMSON (conf: 100%)
17. THIS IS NOT A UNICORN! by BARRY TIMMS GED ADAMSON (conf: 100%)
18. NO, I'm a... FLAMINGO! by CATHARINE ROBERTSON
ANA GOMEZ (conf: 100%)
19. NO, I'M A FLAMINGO! (conf: 90%)
20. DINOSAUR! (conf: 80%)
21. A DINOSA... by BARRY TIMMS GED A... (conf: 80%)
22. NO, I'... FLAM... by CATHARINE ROBERTSON ANA GOMEZ (conf: 80%)
23. HANK GOES HOME by MAUDIE POWELL-TUCK DUNCAN BEEDIE (conf: 90%)
24. MERMAIDS (conf: 100%)
25. THIS IS NOT... (conf: 60%)
"""

def parse_input(text):
    books = []
    # Join lines that might be split, or just use regex over the whole thing.
    # The list is numbered. We can split by line, but some lines like 18 continue on the next line.
    # Let's use a regex to find all numbered entries.
    pattern = re.compile(r'(?P<num>\d+)\.\s+(?P<text>.*?)(?=\s+\(conf:|\n\d+\.|\Z)', re.DOTALL)
    conf_pattern = re.compile(r'\(conf:\s*(\d+)%\)')
    
    matches = list(pattern.finditer(text))
    
    for i, match in enumerate(matches):
        raw_text = match.group('text').replace('\n', ' ').strip()
        num = match.group('num')
        
        # Extract conf from the original text snippet following the text, if possible
        # We can just search for conf from the start of the match to the start of next match
        start_idx = match.start()
        end_idx = matches[i+1].start() if i + 1 < len(matches) else len(text)
        chunk = text[start_idx:end_idx]
        conf_match = conf_pattern.search(chunk)
        conf = int(conf_match.group(1)) if conf_match else 0
        
        # Split by " by "
        parts = re.split(r'\s+by\s+', raw_text, maxsplit=1, flags=re.IGNORECASE)
        title = parts[0].strip()
        author = parts[1].strip() if len(parts) > 1 else None
        
        books.append({
            'num': num,
            'title': title,
            'author': author,
            'conf': conf,
            'raw': chunk.strip()
        })
    return books

def query_hardcover(title, author):
    # Construct GraphQL query
    query_parts = []
    if title:
        safe_title = title.replace('"', '\\"')
        query_parts.append(f'title_query: search(query: "{safe_title}") {{ results }}')
    if author:
        safe_author = author.replace('"', '\\"')
        query_parts.append(f'author_query: search(query: "{safe_author}") {{ results }}')
        
    query = f"""query MyQuery {{
      {' '.join(query_parts)}
    }}"""
    
    response = requests.post(API_URL, headers=HEADERS, json={'query': query})
    if response.status_code != 200:
        print(f"Error querying Hardcover: {response.status_code}")
        return None
        
    data = response.json()
    if 'errors' in data:
        print(f"GraphQL Errors: {data['errors']}")
        return None
        
    return data['data']

def get_best_match(parsed_title, parsed_author, results_str, threshold=0.85):
    if not results_str:
        return None
    
    try:
        results = json.loads(results_str) if isinstance(results_str, str) else results_str
        hits = results.get('hits', [])
        best_match = None
        best_ratio = 0
        
        for hit in hits:
            doc = hit.get('document', {})
            hit_title = doc.get('title', '')
            hit_authors = doc.get('author_names', [])
            
            # Calculate title similarity
            title_ratio = difflib.SequenceMatcher(None, parsed_title.lower(), hit_title.lower()).ratio()
            
            # If the title similarity meets our strict threshold, we evaluate it
            if title_ratio >= threshold and title_ratio > best_ratio:
                # If author was provided, ensure it loosely matches one of the authors
                if parsed_author:
                    author_matched = False
                    for ha in hit_authors:
                        if difflib.SequenceMatcher(None, parsed_author.lower(), ha.lower()).ratio() > 0.6:
                            author_matched = True
                            break
                    if not author_matched:
                        continue # author didn't match well enough, discard this hit
                
                best_ratio = title_ratio
                best_match = doc
                
        return best_match
    except Exception as e:
        print(f"Error parsing results: {e}")
        return None

def verify_book(book):
    title = book['title']
    author = book['author']
    
    data = query_hardcover(title, author)
    if not data:
        return False, "API Error"
        
    # We check the title query results first
    match = get_best_match(title, author, data.get('title_query', {}).get('results'))
    
    # If no match on title query, and author was provided, we can try the author query results
    if not match and author:
        match = get_best_match(title, author, data.get('author_query', {}).get('results'))
        
    if match:
        isbns = match.get('isbns', [])
        isbn_str = isbns[0] if isbns else "No ISBN"
        authors = ", ".join(match.get('author_names', []))
        return True, f"Matched '{match.get('title')}' by {authors} (ISBN: {isbn_str})"
    else:
        return False, "No match passed the similarity threshold"

def main():
    print("Parsing books...")
    books = parse_input(INPUT_TEXT)
    
    print(f"Found {len(books)} books. Verifying against Hardcover API...")
    print("-" * 50)
    
    for book in books:
        print(f"Checking [{book['num']}] Title: '{book['title']}', Author: '{book['author']}'")
        is_real, reason = verify_book(book)
        if is_real:
            print(f"[REAL] BOOK: {reason}")
        else:
            print(f"[ARTIFACT]: {reason}")
        print()

if __name__ == '__main__':
    main()
