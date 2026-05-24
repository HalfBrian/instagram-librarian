from instagrapi import Client
import shutil
import os

BOOK_EMOJI = "\U0001f4d6"  # 📖


def _get_msg_dict(msg) -> dict:
    """Safely extract a message as a plain dict regardless of Pydantic version."""
    if hasattr(msg, 'model_dump'):
        return msg.model_dump()
    elif hasattr(msg, 'dict'):
        return msg.dict()
    return vars(msg)


def _has_book_reaction(msg_dict: dict) -> bool:
    """Returns True if the message has a 📖 emoji reaction from any user."""
    reactions = msg_dict.get('reactions')
    if not reactions:
        return False
    # reactions may be a dict or a Pydantic model
    if hasattr(reactions, 'model_dump'):
        reactions = reactions.model_dump()
    elif hasattr(reactions, 'dict'):
        reactions = reactions.dict()
    
    emojis = reactions.get('emojis', []) if isinstance(reactions, dict) else []
    for e in emojis:
        emoji_val = e.get('emoji') if isinstance(e, dict) else getattr(e, 'emoji', None)
        if emoji_val == BOOK_EMOJI:
            return True
    return False


def poll_book_reacted_reels(cl: Client, thread_count: int = 5, messages_per_thread: int = 10):
    """
    Polls recent DM threads for Reel messages that have a 📖 emoji reaction.
    Returns a list of dicts with message and thread details.
    """
    print("Polling Instagram DMs for book-reacted Reels...")
    threads = cl.direct_threads(thread_count)

    media_messages = []

    for thread in threads:
        messages = cl.direct_messages(thread.id, messages_per_thread)
        for msg in messages:
            msg_dict = _get_msg_dict(msg)

            # Skip messages without a 📖 reaction
            if not _has_book_reaction(msg_dict):
                continue

            # Case 1: direct clip / reel on the message object
            if hasattr(msg, 'clip') and msg.clip:
                media_messages.append({
                    "thread_id": thread.id,
                    "user_id": str(msg.user_id),
                    "message_id": str(msg.id),
                    "video_url": str(msg.clip.video_url),
                    "pk": msg.clip.pk,
                    "msg_obj": msg,
                })
                continue

            # Case 2: reel shared as an XMA share
            xma_raw = msg_dict.get('xma_share')
            if xma_raw:
                xma = xma_raw if isinstance(xma_raw, dict) else (
                    xma_raw.model_dump() if hasattr(xma_raw, 'model_dump') else vars(xma_raw)
                )
                if xma.get('video_url'):
                    video_url = str(xma['video_url'])
                    try:
                        pk = cl.media_pk_from_url(video_url)
                        media_messages.append({
                            "thread_id": thread.id,
                            "user_id": str(msg.user_id),
                            "message_id": str(msg.id),
                            "video_url": video_url,
                            "pk": pk,
                            "msg_obj": msg,
                        })
                    except Exception as e:
                        print(f"  Failed to parse XMA share PK: {e}")

    print(f"Found {len(media_messages)} book-reacted Reel(s) to process.")
    return media_messages


def download_visual_media(cl: Client, pk: int, media_type: int, output_dir: str) -> list[str]:
    """Downloads a video, photo, or album from Instagram. Returns a list of local paths."""
    print(f"Downloading visual media {pk} (type {media_type})...")
    paths = []
    try:
        if media_type == 8: # Carousel
            downloaded = cl.album_download(pk, folder=output_dir)
            paths.extend([str(p) for p in downloaded if p])
        elif media_type == 1: # Photo
            path = cl.photo_download(pk, folder=output_dir)
            if path: paths.append(str(path))
        elif media_type == 2: # Video
            try:
                path = cl.video_download(pk, folder=output_dir)
                if path: paths.append(str(path))
            except Exception as e:
                print(f"  video_download failed: {e}")
                path = cl.clip_download(pk, folder=output_dir)
                if path: paths.append(str(path))
    except Exception as e:
        print(f"  Media download failed: {e}")
    return paths


def send_book_messages(cl: Client, thread_id: str, books: list, reply_to_msg=None) -> list[str]:
    """
    Sends a single consolidated DM message with all extracted books.
    Returns the list of sent message IDs (which will be a list of 1).
    """
    lines = ["📖 I found these books:\n"]
    for i, book in enumerate(books):
        title = book.get('title', 'Unknown Title')
        author = book.get('author')
        confidence = book.get('confidence', 0.0)

        if author:
            lines.append(f"{i+1}. *{title}* by {author} (conf: {confidence:.0%})")
        else:
            lines.append(f"{i+1}. *{title}* (conf: {confidence:.0%})")

    lines.append("\n👍 approve all · 💬 reply to edit")
    lines.append("— 🦡")
    
    text = "\n".join(lines)
    result = cl.direct_send(text=text, thread_ids=[thread_id], reply_to_message=reply_to_msg)
    
    if result:
        print(f"  Sent consolidated book message.")
        return [str(result.id)]
    return []
