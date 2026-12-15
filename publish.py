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


def targets(kinds):
    """Which platform posts one schedule entry makes."""
    out = []
    if "feed" in kinds:
        out += ["instagram_feed", "facebook"]
    if "story" in kinds:
        out.append("instagram_story")
    if "reel" in kinds:
        out += ["instagram_reel", "facebook_video"]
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
    raise ValueError(target)
