import os
from config import load_config
from ingestion.ig_auth import authenticate
from ingestion.ig_poller import poll_book_reacted_reels, download_visual_media, send_book_messages
from ingestion.media_processor import extract_audio
from ingestion.extractor import extract_books_from_audio, extract_books_from_caption, extract_books_from_frames
from ingestion.frame_extractor import export_frames
from state_manager import is_processed, mark_processed
import json

def cleanup_files(*files):
    for f in files:
        if f and os.path.exists(f):
            os.remove(f)
            print(f"  Cleaned up {f}")

def process_reel(cl, reel: dict):
    """
    Full pipeline for a single book-reacted Reel.
    Extraction Hierarchy: Caption -> Frames -> Audio
    """
    message_id = reel["message_id"]
    thread_id = reel["thread_id"]
    pk = reel['pk']
    
    books = []

    try:
        # STEP 1: Caption Extraction
        print("  [1] Checking caption...")
        try:
            media_info = cl.media_info(pk)
            caption_text = media_info.caption_text if media_info else ""
        except Exception as e:
            print(f"  Failed to fetch media info for caption: {e}")
            caption_text = ""

        summary = ""
        if caption_text:
            caption_result = extract_books_from_caption(caption_text)
            books = caption_result.get("books", [])
            summary = caption_result.get("summary", "")
            if summary:
                print(f"  -> Reel Summary: {summary}")
            if books:
                print(f"  -> Found {len(books)} book(s) in caption!")

        media_type = media_info.media_type if 'media_info' in locals() and media_info else None
        
        # STEP 2: Visual Media / Frame Extraction
        frames_dir = f"temp_media_{message_id}"
        downloaded_paths = []
        video_path = None
        
        if not books and media_type:
            print(f"  [2] Checking visual media (type {media_type})...")
            os.makedirs(frames_dir, exist_ok=True)
            downloaded_paths = download_visual_media(cl, pk, media_type, frames_dir)
            
            frame_paths = []
            if media_type == 2 and downloaded_paths:
                video_path = downloaded_paths[0]
                frame_paths = export_frames(video_path, output_dir=frames_dir)
            elif media_type in (1, 8):
                frame_paths = downloaded_paths

            if frame_paths:
                books = extract_books_from_frames(frame_paths)
                if books:
                    print(f"  -> Found {len(books)} book(s) in visual media!")

        # STEP 3: Audio Transcription
        audio_path = f"temp_audio_{message_id}.mp3"
        
        if not books and media_type == 2 and video_path:
            print("  [3] Checking audio transcription...")
            audio_file = extract_audio(video_path, audio_path)
            books = extract_books_from_audio(audio_file)
            if books:
                print(f"  -> Found {len(books)} book(s) in audio!")

        # FINALIZE
        print(f"\n  Total extracted {len(books)} book(s):")
        print(json.dumps(books, indent=4))

        if books:
            sent_ids = send_book_messages(cl, thread_id, books, reply_to_msg=reel.get("msg_obj"))
            print(f"  Sent {len(sent_ids)} book message(s) into the thread.")
        else:
            cl.direct_send(
                text="I processed that Reel but couldn't find any book recommendations. Try another!\n— 🦡",
                thread_ids=[thread_id],
                reply_to_message=reel.get("msg_obj")
            )

        mark_processed(message_id)

    except Exception as e:
        print(f"  Pipeline error for message {message_id}: {e}")
    finally:
        # Cleanup video, audio, and frames
        if 'video_path' in locals() and video_path: cleanup_files(video_path)
        if 'audio_path' in locals() and audio_path: cleanup_files(audio_path)
        if 'frames_dir' in locals() and os.path.exists(frames_dir):
            for f in os.listdir(frames_dir):
                try:
                    os.remove(os.path.join(frames_dir, f))
                except Exception:
                    pass
            try:
                os.rmdir(frames_dir)
                print(f"  Cleaned up {frames_dir}")
            except Exception:
                pass

def main():
    try:
        config = load_config()
    except ValueError as e:
        print(e)
        return

    # 1. Authenticate
    cl = authenticate(
        username=config["INSTAGRAM_USERNAME"],
        password=config["INSTAGRAM_PASSWORD"],
        pyotp_url=config["PYOTP_URL"]
    )

    # 2. Poll for book-reacted Reels
    reels = poll_book_reacted_reels(cl, thread_count=10, messages_per_thread=50)
    if not reels:
        print("No book-reacted Reels found. Nothing to do.")
        return

    # 3. Process each unprocessed Reel
    for reel in reels:
        message_id = reel["message_id"]
        if message_id != "32807627579113991427306384934305792":
            continue

        if is_processed(message_id):
            print(f"Skipping already-processed message: {message_id}")
            continue

        print(f"\nProcessing reel from user {reel['user_id']} (msg: {message_id})...")
        process_reel(cl, reel)

if __name__ == "__main__":
    main()
