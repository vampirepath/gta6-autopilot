"""Upload video.mp4 to the channel behind YT_REFRESH_TOKEN. Stays private unless meta.json says otherwise."""
import json, os
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

m = json.load(open("meta.json", encoding="utf-8"))
c = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], token_uri="https://oauth2.googleapis.com/token",
                client_id=os.environ["YT_CLIENT_ID"], client_secret=os.environ["YT_CLIENT_SECRET"],
                scopes=["https://www.googleapis.com/auth/youtube.upload"])
yt = build("youtube", "v3", credentials=c, cache_discovery=False)
req = yt.videos().insert(part="snippet,status", media_body=MediaFileUpload("video.mp4", chunksize=-1, resumable=True), body={
    "snippet": {"title": m["title"], "description": m["description"], "tags": m["tags"], "categoryId": "27", "defaultLanguage": "en"},
    "status": {"privacyStatus": m.get("privacy", "private"), "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}})
r = None
while r is None:
    _, r = req.next_chunk()
out = {"id": r["id"], "channel": r["snippet"].get("channelTitle"), "privacy": r["status"]["privacyStatus"]}
json.dump(out, open("result.json", "w"))
print(out)
