import os
from dotenv import load_dotenv

def load_config():
    load_dotenv()
    config = {
        "INSTAGRAM_USERNAME": os.environ.get("INSTAGRAM_USERNAME"),
        "INSTAGRAM_PASSWORD": os.environ.get("INSTAGRAM_PASSWORD"),
        "PYOTP_URL": os.environ.get("PYOTP_URL"),
        "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY")
    }
    
    missing = [k for k, v in config.items() if not v]
    if missing:
        raise ValueError(f"Missing required environment variables: {', '.join(missing)}")
        
    return config
