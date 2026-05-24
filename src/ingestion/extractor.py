import json
from google import genai
from google.genai import types

def extract_books_from_caption(caption_text: str) -> dict:
    """
    Extracts book titles and authors from text (caption) using Gemini.
    Also returns a brief summary of what the reel is about.
    """
    if not caption_text or not caption_text.strip():
        return {"books": [], "summary": ""}

    print(f"Processing caption with Gemini...")
    client = genai.Client()
    
    prompt = f"""
    Read the following Instagram Reel caption.
    First, extract any book recommendations found in the text.
    Second, write a brief 1-sentence summary of what this reel is generally about.
    
    Return a JSON object strictly matching this format:
    {{
        "books": [{{"title": "...", "author": "...", "confidence": 0.0-1.0}}],
        "summary": "..."
    }}
    
    Only include items in the "books" array that appear to be book titles. If the author is not mentioned, omit it.
    If no books are found, leave the array empty.
    
    Caption:
    {caption_text}
    """
    
    try:
        response = client.models.generate_content(
            model="gemini-2.5-pro",
            contents=prompt,
            config={"response_mime_type": "application/json"}
        )
        return json.loads(response.text)
    except Exception as e:
        print(f"  [WARN] Gemini error on caption: {e}")
        return {"books": [], "summary": ""}

def extract_books_from_frames(image_paths: list[str]) -> list:
    """
    Upload each exported frame to Gemini and ask it to identify the book cover.
    Returns a merged list of book candidates across all frames.
    """
    print(f"Processing {len(image_paths)} frames with Gemini...")
    client = genai.Client()
    all_books = []

    prompt = (
        "This image is from an Instagram post showing book covers. "
        "There may be multiple books shown in a single image (e.g. two books per frame). "
        "Read the covers carefully. Extract ALL visible book titles and authors exactly as written. "
        "Return a JSON array of objects strictly matching: "
        '[{"title": "...", "author": "...", "confidence": 0.0-1.0}] '
        "If no book covers are clearly visible (e.g. a blank or text-only slide), return an empty array: []"
    )

    for img_path in image_paths:
        print(f"  [GEMINI] Analysing {img_path} ...")
        image_file = client.files.upload(file=str(img_path))

        try:
            response = client.models.generate_content(
                model="gemini-2.5-pro",
                contents=[prompt, image_file],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                ),
            )
            result = json.loads(response.text)
            if isinstance(result, list):
                for b in result:
                    if b.get("title"):
                        all_books.append(b)
                        print(f"    - {b.get('title')} by {b.get('author', '?')}")
        except Exception as exc:
            print(f"    [WARN] Gemini error for {img_path}: {exc}")
        finally:
            client.files.delete(name=image_file.name)

    # Deduplicate by title (keep highest confidence)
    seen = {}
    for book in all_books:
        title = (book.get("title") or "").lower().strip()
        if not title:
            continue
        if title not in seen or book.get("confidence", 0) > seen[title].get("confidence", 0):
            seen[title] = book

    return list(seen.values())

def extract_books_from_audio(audio_path: str) -> list:
    """
    Uploads the audio to Gemini and prompts it to extract book titles and authors.
    """
    print(f"Processing {audio_path} with Gemini...")
    client = genai.Client()
    
    prompt = """
    Listen to this book recommendation audio and extract all mentioned books.
    Return a JSON array: [{"title": "...", "author": "...", "confidence": 0.0-1.0}]
    Only include items that appear to be book titles. If the author is not mentioned, omit it.
    If no books are found, return an empty array [].
    """
    
    audio_file = client.files.upload(file=audio_path)
    print("  Audio uploaded successfully.")
    
    try:
        response = client.models.generate_content(
            model="gemini-2.5-pro",
            contents=[prompt, audio_file],
            config={"response_mime_type": "application/json"}
        )
        
        return json.loads(response.text)
    except Exception as e:
        print(f"  [WARN] Gemini error on audio: {e}")
        return []
    finally:
        client.files.delete(name=audio_file.name)
        print("  Gemini temporary file deleted.")
