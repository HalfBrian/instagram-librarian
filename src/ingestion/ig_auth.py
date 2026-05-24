import os
import urllib.parse
import base64
from instagrapi import Client
import pyotp

def get_totp_code(pyotp_url: str) -> str:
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

def authenticate(username, password, pyotp_url, session_file="ig_session.json") -> Client:
    cl = Client()
    
    if os.path.exists(session_file):
        cl.load_settings(session_file)
        print("Loaded existing Instagram session from file.")
        
    try:
        # Check if the loaded session is valid. If not, it attempts a normal login.
        cl.login(username, password)
        print("Successfully logged in to Instagram!")
    except Exception as e:
        print(f"Standard login failed or session expired: {e}")
        print("Attempting to re-authenticate with a new 2FA code...")
        
        try:
            verif_code = get_totp_code(pyotp_url)
            print("Generated new 2FA Code.")
        except Exception as pyotp_e:
            raise RuntimeError(f"Failed to generate TOTP code: {pyotp_e}")
            
        cl.set_settings({})  # Clear any invalid settings
        cl.login(username, password, verification_code=verif_code)
        print("Successfully logged in with 2FA!")

    # Save session state for next time
    cl.dump_settings(session_file)
    print("Session state saved.")
    
    return cl
