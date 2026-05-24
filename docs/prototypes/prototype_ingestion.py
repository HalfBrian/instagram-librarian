import os
import time
from instagrapi import Client
import whisper
import ffmpeg
from openai import OpenAI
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

# 3. Transcribe Audio
def transcribe_audio(audio_path):
    print(f"Transcribing {audio_path}...")
    model = whisper.load_model("base")
    result = model.transcribe(audio_path)
    print("Transcript:", result["text"])
    return result["text"]

# 4. Extract Books using LLM
def extract_books(transcript):
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    prompt = f"""
    Given this transcript from a book recommendation video, extract all mentioned books.
    Return a JSON array: [{{"title": "...", "author": "...", "confidence": 0.0-1.0}}]
    Only include items that appear to be book titles. If the author is not mentioned, omit it.
    
    Transcript: {transcript}
    """
    
    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        response_format={ "type": "json_object" }
    )
    
    return json.loads(response.choices[0].message.content)

def run_prototype():
    ig_username = os.getenv("IG_USERNAME")
    ig_password = os.getenv("IG_PASSWORD")
    
    # Mock video for testing without IG login if needed, or uncomment poll_dms
    # video_path = poll_dms(ig_username, ig_password)
    video_path = "sample_reel.mp4" 
    
    if os.path.exists(video_path):
        audio_path = extract_audio(video_path)
        transcript = transcribe_audio(audio_path)
        books = extract_books(transcript)
        
        print("Extracted Books:")
        print(json.dumps(books, indent=2))
    else:
        print(f"Video file {video_path} not found. Please provide a sample reel.")

if __name__ == "__main__":
    run_prototype()
