# Ingestion & Extraction Prototype

This prototype validates the Instagram Reel ingestion and data extraction pipeline. It tests DM polling with `instagrapi`, audio extraction with `ffmpeg`, transcription via Whisper, and structured JSON parsing via an LLM.

## Prerequisites
- `pip install instagrapi ffmpeg-python google-genai`
- `ffmpeg` installed on the system path
- `.env` configured with `IG_USERNAME`, `IG_PASSWORD`, `GEMINI_API_KEY`

## Prototype Code (`prototype_ingestion.py`)

```python
import os
import time
from instagrapi import Client
import ffmpeg
from google import genai
import json

# 1. Instagram DM Polling
def poll_dms(username, password):
    cl = Client()
    # In production, load/dump settings to avoid re-login limits
    cl.login(username, password)
    
    threads = cl.direct_threads(selected_filter="unread")
    for thread in threads:
        messages = cl.direct_messages(thread_id=thread.id)
        for msg in messages:
            # Check if message contains a Reel/Video
            if msg.clip or (msg.video_call_action and msg.video_call_action.video_id):
                print(f"Found reel in thread {thread.id} from {msg.user_id}")
                # For prototype, we mock the download. 
                # Instagrapi: cl.video_download(msg.clip.pk, "downloaded_reel.mp4")
                return "downloaded_reel.mp4"
    return None

# 2. Extract Audio
def extract_audio(video_path, audio_path="audio.mp3"):
    print(f"Extracting audio from {video_path}")
    ffmpeg.input(video_path).output(audio_path, acodec='libmp3lame').run(overwrite_output=True)
    return audio_path

# 3. Extract Books using Gemini (Audio + Extraction)
def extract_books_from_audio(audio_path):
    print(f"Processing {audio_path} with Gemini...")
    client = genai.Client()
    
    prompt = """
    Listen to this book recommendation audio and extract all mentioned books.
    Return a JSON array: [{"title": "...", "author": "...", "confidence": 0.0-1.0}]
    Only include items that appear to be book titles. If the author is not mentioned, omit it.
    """
    
    audio_file = client.files.upload(file=audio_path)
    
    response = client.models.generate_content(
        model="gemini-3.1-pro",
        contents=[prompt, audio_file],
        config={"response_mime_type": "application/json"}
    )
    
    return json.loads(response.text)

def run_prototype():
    # Mock video for testing without IG login
    # video_path = poll_dms(os.getenv("IG_USERNAME"), os.getenv("IG_PASSWORD"))
    video_path = "sample_reel.mp4" 
    
    if os.path.exists(video_path):
        audio_path = extract_audio(video_path)
        books = extract_books_from_audio(audio_path)
        
        print("Extracted Books:")
        print(json.dumps(books, indent=2))

if __name__ == "__main__":
    run_prototype()
```

## Running the Prototype
1. Drop a sample `.mp4` video of a book recommendation into the directory and name it `sample_reel.mp4`.
2. Run `python prototype_ingestion.py`.
3. Verify that the output correctly identifies the books mentioned in the audio.
