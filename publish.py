"""Post images to Instagram and a Facebook Page with Meta's Graph API.

Settings come from environment variables (GitHub Secrets in the workflow):
  POSTING          "live" to really post. Any other value = dry run (prints only).
  META_PAGE_TOKEN  Long-lived Page access token with these permissions:
                   instagram_basic, instagram_content_publish,
                   pages_show_list, pages_read_engagement, pages_manage_posts
  IG_USER_ID       ID of the Instagram professional account linked to the Page
  FB_PAGE_ID       ID of the Facebook Page
  IMAGE_BASE_URL   Public web address of the repository files, ending in "/"
  GRAPH_VERSION    Optional. Default v27.0 (the version the Graph API Explorer showed on 2026-12-13)
"""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


class PublishError(Exception):
    pass


def live():
    return os.environ.get("POSTING", "").lower() == "live"


def _graph():
    return f"https://graph.facebook.com/{os.environ.get('GRAPH_VERSION') or 'v27.0'}"


def _call(method, path, params):
    params = {**params, "access_token": os.environ["META_PAGE_TOKEN"]}
    data = urllib.parse.urlencode(params).encode()
    url = f"{_graph()}/{path}"
    if method == "GET":
        req = urllib.request.Request(f"{url}?{data.decode()}")
    else:
        req = urllib.request.Request(url, data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        body = body.replace(os.environ["META_PAGE_TOKEN"], "***")
        raise PublishError(f"{method} {path} failed: {e.code} {body}") from None


def _wait_ready(container_id, timeout=120):
    """Instagram must finish fetching the image before it can be published."""
    end = time.time() + timeout
    while time.time() < end:
        status = _call("GET", container_id, {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise PublishError(f"Instagram could not process container {container_id}: {status}")
        time.sleep(4)
    raise PublishError(f"Instagram container {container_id} was not ready after {timeout} s")


def instagram_feed(urls, caption):
    ig = os.environ["IG_USER_ID"]
    if len(urls) == 1:
        cid = _call("POST", f"{ig}/media", {"image_url": urls[0], "caption": caption})["id"]
    else:
        children = []
        for u in urls:
            child = _call("POST", f"{ig}/media", {"image_url": u, "is_carousel_item": "true"})["id"]
            _wait_ready(child)
            children.append(child)
        cid = _call("POST", f"{ig}/media", {"media_type": "CAROUSEL",
                                             "children": ",".join(children),
                                             "caption": caption})["id"]
    _wait_ready(cid)
    return _call("POST", f"{ig}/media_publish", {"creation_id": cid})["id"]


def instagram_story(url):
    ig = os.environ["IG_USER_ID"]
    cid = _call("POST", f"{ig}/media", {"image_url": url, "media_type": "STORIES"})["id"]
    _wait_ready(cid)
    return _call("POST", f"{ig}/media_publish", {"creation_id": cid})["id"]


def facebook(urls, caption):
    page = os.environ["FB_PAGE_ID"]
    if len(urls) == 1:
        return _call("POST", f"{page}/photos", {"url": urls[0], "caption": caption})["id"]
    media = [_call("POST", f"{page}/photos", {"url": u, "published": "false"})["id"]
             for u in urls]
    params = {"message": caption}
    for i, m in enumerate(media):
        params[f"attached_media[{i}]"] = json.dumps({"media_fbid": m})
    return _call("POST", f"{page}/feed", params)["id"]


def check():
    """Read-only test of the token and IDs. Posts nothing. Returns lines to print."""
    ig, page = os.environ["IG_USER_ID"], os.environ["FB_PAGE_ID"]
    me = _call("GET", "me", {"fields": "id,name"})
    if me.get("id") != page:
        raise PublishError(f"META_PAGE_TOKEN belongs to '{me.get('name')}', not to FB_PAGE_ID. "
                           "Use the Page token from me/accounts, not the user token.")
    acct = _call("GET", ig, {"fields": "username"})
    limit = _call("GET", f"{ig}/content_publishing_limit", {"fields": "quota_usage,config"})
    quota = (limit.get("data") or [{}])[0]
    return [f"Facebook Page: {me['name']} ({page})",
            f"Instagram account: @{acct.get('username')} ({ig})",
            f"Instagram posts used in the last 24 hours: {quota.get('quota_usage')} "
            f"of {quota.get('config', {}).get('quota_total')}",
            "Connection OK. Nothing was posted."]


def instagram_reel(url, caption):
    """Video as a Reel, also shown in the main feed. Video processing can take minutes."""
    ig = os.environ["IG_USER_ID"]
    cid = _call("POST", f"{ig}/media", {"media_type": "REELS", "video_url": url,
                                         "caption": caption, "share_to_feed": "true"})["id"]
    _wait_ready(cid, timeout=600)
    return _call("POST", f"{ig}/media_publish", {"creation_id": cid})["id"]


def facebook_video(url, caption):
    page = os.environ["FB_PAGE_ID"]
    return _call("POST", f"{page}/videos", {"file_url": url, "description": caption})["id"]


# ----------------------------------------------------------------- YouTube Shorts
# Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN (made once with yt_auth.py).
# Until YouTube passes the app's audit, YouTube keeps API uploads private.

def youtube_ready():
    return all(os.environ.get(k) for k in ("YT_CLIENT_ID", "YT_CLIENT_SECRET",
                                           "YT_REFRESH_TOKEN"))


def _yt_token():
    data = urllib.parse.urlencode({
        "client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
        "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"}).encode()
    try:
        with urllib.request.urlopen("https://oauth2.googleapis.com/token", data, timeout=30) as r:
            return json.load(r)["access_token"]
    except urllib.error.HTTPError as e:
        raise PublishError(f"YouTube sign-in failed: {e.code} {e.read().decode(errors='replace')}"
                           ) from None


def _yt_title(caption):
    first = caption.strip().splitlines()[0]
    first = first.split(", by price change")[0].split(". Ranked by")[0]
    title = first if len(first) <= 90 else first[:87].rsplit(" ", 1)[0] + "..."
    return title + " #Shorts"


def youtube_short(url, caption, privacy="public"):
    """Uploads the MP4 at url (or a local file path) as a YouTube Short."""
    if os.path.exists(url):
        with open(url, "rb") as f:
            video = f.read()
    else:
        with urllib.request.urlopen(url, timeout=120) as r:
            video = r.read()
    token = _yt_token()
    meta = {"snippet": {"title": _yt_title(caption), "description": caption[:4900],
                        "categoryId": "27", "tags": ["stocks", "stock market", "investing"]},
            "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos"
        "?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(), method="POST",
        headers={"Authorization": f"Bearer {token}",
                 "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4",
                 "X-Upload-Content-Length": str(len(video))})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            upload_url = r.headers["Location"]
        put = urllib.request.Request(upload_url, data=video, method="PUT",
                                     headers={"Authorization": f"Bearer {token}",
                                              "Content-Type": "video/mp4"})
        with urllib.request.urlopen(put, timeout=600) as r:
            return json.load(r)["id"]
    except urllib.error.HTTPError as e:
        raise PublishError(f"YouTube upload failed: {e.code} {e.read().decode(errors='replace')}"
                           ) from None


def targets(kinds):
    """Which platform posts one schedule entry makes."""
    out = []
    if "feed" in kinds:
        out += ["instagram_feed", "facebook"]
    if "story" in kinds:
        out.append("instagram_story")
    if "reel" in kinds:
        out += ["instagram_reel", "facebook_video"]
        if youtube_ready():
            out.append("youtube_short")
    return out


def send(target, urls, caption):
    if target == "instagram_feed":
        return instagram_feed(urls, caption)
    if target == "instagram_story":
        return instagram_story(urls[0])
    if target == "facebook":
        return facebook(urls, caption)
    if target == "instagram_reel":
        return instagram_reel(urls[0], caption)
    if target == "facebook_video":
        return facebook_video(urls[0], caption)
    if target == "youtube_short":
        return youtube_short(urls[0], caption)
    raise ValueError(target)
