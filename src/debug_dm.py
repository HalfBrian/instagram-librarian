import os
from dotenv import load_dotenv
from instagrapi import Client

load_dotenv("../.env")
cl = Client()
cl.load_settings("ig_session.json")
cl.login(os.environ.get("INSTAGRAM_USERNAME"), os.environ.get("INSTAGRAM_PASSWORD"))

threads = cl.direct_threads(3)
for t in threads:
    print(f"\n--- Thread: {[u.username for u in t.users]} ---")
    messages = cl.direct_messages(t.id, 5)
    for msg in messages:
        # Use model_dump() for pydantic v2
        msg_dict = msg.model_dump() if hasattr(msg, 'model_dump') else (msg.dict() if hasattr(msg, 'dict') else vars(msg))
        print(f"Msg {msg.id} ({msg.item_type}):")
        
        found_reactions = False
        for key in list(msg_dict.keys()):
            if 'react' in key.lower() or 'like' in key.lower() or 'emoji' in key.lower():
                val = msg_dict[key]
                if val:
                    val_str = str(val).encode('unicode_escape').decode('utf-8')
                    print(f"  [{key}]: {val_str}")
                    found_reactions = True
                    
        if 'reactions' in msg_dict and msg_dict['reactions'] and not found_reactions:
            val_str = str(msg_dict['reactions']).encode('unicode_escape').decode('utf-8')
            print(f"  [reactions]: {val_str}")
