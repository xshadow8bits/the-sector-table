"""One-time YouTube sign-in. Run it on your own computer, not in GitHub.

    python yt_auth.py [path to the client JSON from Google Cloud]

It opens the browser. Sign in with the account that owns the channel and select the
channel. It then shows the 3 values to paste into GitHub Secrets:
YT_CLIENT_ID, YT_CLIENT_SECRET and YT_REFRESH_TOKEN.
"""
import glob
import http.server
import json
import os
import secrets
import sys
import urllib.parse
import urllib.request
import webbrowser

SCOPE = "https://www.googleapis.com/auth/youtube.upload"


def find_client_file():
    if len(sys.argv) > 1:
        return sys.argv[1]
    home = os.path.expanduser("~")
    found = sorted(glob.glob(os.path.join(home, "Downloads", "client_secret_*.json")) +
                   glob.glob(os.path.join(home, "yt_client.json")), key=os.path.getmtime)
    if not found:
        sys.exit("Client JSON not found. Give its path: python yt_auth.py C:\\path\\file.json")
    return found[-1]


def main():
    client = json.load(open(find_client_file(), encoding="utf-8"))["installed"]
    state = secrets.token_urlsafe(16)
    got = {}

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            if q.get("state", [""])[0] == state:
                got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal.")

        def log_message(self, *a):
            pass

    server = http.server.HTTPServer(("127.0.0.1", 0), Handler)
    redirect = f"http://127.0.0.1:{server.server_port}"
    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode({
        "client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code",
        "scope": SCOPE, "access_type": "offline", "prompt": "consent", "state": state})
    print("Opening the browser for the Google sign-in...")
    webbrowser.open(url)
    while "code" not in got and "error" not in got:
        server.handle_request()
    if "error" in got:
        sys.exit(f"Sign-in stopped: {got['error']}")

    data = urllib.parse.urlencode({
        "code": got["code"], "client_id": client["client_id"],
        "client_secret": client["client_secret"], "redirect_uri": redirect,
        "grant_type": "authorization_code"}).encode()
    with urllib.request.urlopen("https://oauth2.googleapis.com/token", data, timeout=30) as r:
        token = json.load(r)
    if "refresh_token" not in token:
        sys.exit("Google gave no refresh token. Run the script again.")

    print("\nSign-in worked. Add these 3 values in GitHub > Settings > Secrets and variables"
          " > Actions > New repository secret:\n")
    print("YT_CLIENT_ID\n" + client["client_id"] + "\n")
    print("YT_CLIENT_SECRET\n" + client["client_secret"] + "\n")
    print("YT_REFRESH_TOKEN\n" + token["refresh_token"] + "\n")
    print("Do not share these values. Close this window when you are done.")


if __name__ == "__main__":
    main()
