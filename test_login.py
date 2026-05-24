import os
import urllib.parse
import base64
from dotenv import load_dotenv
from instagrapi import Client
import pyotp

def get_totp_code(pyotp_url):
    # Parse the data parameter from otpauth-migration URL
    parsed_url = urllib.parse.urlparse(pyotp_url)
    query_params = urllib.parse.parse_qs(parsed_url.query)
    data = query_params.get("data", [None])[0]
    
    if not data:
        raise ValueError("Could not find 'data' parameter in PYOTP_URL")
        
    b = base64.b64decode(urllib.parse.unquote(data))
    secret = b[4:24]
    secret_b32 = base64.b32encode(secret).decode()
    totp = pyotp.TOTP(secret_b32)
    return totp.now()

def test_login():
    load_dotenv()
    username = os.environ.get("INSTAGRAM_USERNAME")
    password = os.environ.get("INSTAGRAM_PASSWORD")
    pyotp_url = os.environ.get("PYOTP_URL")
    
    if not username or not password or not pyotp_url:
        print("Missing required environment variables in .env file.")
        return
        
    print(f"Attempting to log in as: {username}")
    cl = Client()
    
    session_file = "ig_session.json"
    if os.path.exists(session_file):
        cl.load_settings(session_file)
        print("Loaded existing session from file.")
        
    try:
        # Instagrapi's login() automatically verifies the loaded session.
        # If valid, it succeeds without a new login. If invalid or missing, it tries a normal login.
        cl.login(username, password)
        print("Successfully logged in!")
    except Exception as e:
        print(f"Standard login failed or session expired: {e}")
        print("Attempting to re-authenticate with a new 2FA code...")
        
        try:
            verif_code = get_totp_code(pyotp_url)
            print(f"Generated new 2FA Code: {verif_code}")
        except Exception as pyotp_e:
            print(f"Failed to generate TOTP code: {pyotp_e}")
            return
            
        cl.set_settings({})  # Clear any invalid settings
        cl.login(username, password, verification_code=verif_code)
        print("Successfully logged in with 2FA!")

    # Save session state for next time
    cl.dump_settings(session_file)
    print("Session state saved.")
        
    try:
        # Get the last direct message
        print("Fetching the latest direct message...")
        threads = cl.direct_threads(1)
        if threads:
            last_thread = threads[0]
            messages = cl.direct_messages(last_thread.id, 1)
            if messages:
                last_msg = messages[0]
                text = last_msg.text if hasattr(last_msg, 'text') else "Non-text message"
                print(f"Last DM Thread ID: {last_thread.id}")
                print(f"Message from {last_msg.user_id}: {text}")
                
                # If there's a clip/reel attached, print its details
                if hasattr(last_msg, 'clip') and last_msg.clip:
                    print(f"Reel attached! Video URL: {last_msg.clip.video_url}")
            else:
                print("No messages in the thread.")
        else:
            print("No direct message threads found.")
            
    except Exception as e:
        print(f"Failed to fetch messages: {e}")

if __name__ == "__main__":
    test_login()
