import os
from dotenv import load_dotenv
from instagrapi import Client

load_dotenv("../.env")
cl = Client()
cl.load_settings("ig_session.json")
cl.login(os.environ.get("INSTAGRAM_USERNAME"), os.environ.get("INSTAGRAM_PASSWORD"))

pk = 3889226885138064845
print(f"Fetching media info for PK: {pk}")
try:
    media = cl.media_info(pk)
    print(f"Media Type: {media.media_type} (1=Photo, 2=Video, 8=Carousel/Album)")
    print(f"Product Type: {media.product_type}")
    if media.media_type == 8:
        print(f"Carousel Resources: {len(media.resources)}")
        for i, res in enumerate(media.resources):
            print(f"  Resource {i}: type={res.media_type}, video_url={res.video_url}")
except Exception as e:
    print(f"Error fetching media info: {e}")
