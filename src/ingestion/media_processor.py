import ffmpeg
import os

def extract_audio(video_path: str, audio_path: str = "extracted_audio.mp3") -> str:
    """
    Extracts audio from an mp4 file using ffmpeg.
    """
    print(f"Extracting audio from {video_path}...")
    if not os.path.exists(video_path):
        raise FileNotFoundError(f"Video file not found: {video_path}")
        
    ffmpeg.input(video_path).output(audio_path, acodec='libmp3lame').run(overwrite_output=True, quiet=True)
    return audio_path
