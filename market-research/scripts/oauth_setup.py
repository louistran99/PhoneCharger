#!/usr/bin/env python3
"""One-time OAuth setup for Etsy API access.

Opens a browser for authorization, receives the callback on a local server,
and writes ETSY_REFRESH_TOKEN to .env in the repo root.
"""

from __future__ import annotations

import base64
import hashlib
import os
import secrets
import threading
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests
from dotenv import dotenv_values, set_key

REDIRECT_URI = "http://127.0.0.1:8080/callback"
AUTH_URL = "https://www.etsy.com/oauth/connect"
TOKEN_URL = "https://api.etsy.com/v3/public/oauth/token"
SCOPES = "shops_r listings_r"

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
ENV_PATH = REPO_ROOT / ".env"


def _generate_pkce() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(32)
    challenge = base64.urlsafe_b64encode(
        hashlib.sha256(verifier.encode()).digest()
    ).rstrip(b"=").decode()
    return verifier, challenge


def _load_env() -> dict[str, str]:
    if not ENV_PATH.exists():
        example = Path(__file__).resolve().parent.parent / ".env.example"
        if example.exists():
            ENV_PATH.write_text(example.read_text(encoding="utf-8"), encoding="utf-8")
            print(f"Created {ENV_PATH} from .env.example — fill in your credentials first.")
        else:
            print(f"Create {ENV_PATH} with ETSY_API_KEY and ETSY_CLIENT_ID before running.")
            raise SystemExit(1)
    return {k: v for k, v in dotenv_values(ENV_PATH).items() if v}


def _exchange_code(
    code: str, verifier: str, client_id: str
) -> dict:
    response = requests.post(
        TOKEN_URL,
        data={
            "grant_type": "authorization_code",
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "code": code,
            "code_verifier": verifier,
        },
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=30,
    )
    if not response.ok:
        raise SystemExit(f"Token exchange failed: {response.status_code} {response.text}")
    return response.json()


def main() -> None:
    env = _load_env()
    client_id = env.get("ETSY_CLIENT_ID")
    if not client_id:
        raise SystemExit(f"Set ETSY_CLIENT_ID in {ENV_PATH}")

    verifier, challenge = _generate_pkce()
    state = secrets.token_urlsafe(16)

    params = urllib.parse.urlencode(
        {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "scope": SCOPES,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    auth_url = f"{AUTH_URL}?{params}"

    result: dict[str, str] = {}

    class CallbackHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            if parsed.path != "/callback":
                self.send_error(404)
                return
            query = urllib.parse.parse_qs(parsed.query)
            if "error" in query:
                result["error"] = query["error"][0]
            else:
                result["code"] = query.get("code", [""])[0]
                result["state"] = query.get("state", [""])[0]
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<h1>Authorization complete. You can close this tab.</h1>")

        def log_message(self, format: str, *args: object) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 8080), CallbackHandler)
    thread = threading.Thread(target=server.handle_request)
    thread.start()

    print("Opening browser for Etsy authorization...")
    print(f"If it does not open, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)
    thread.join(timeout=120)
    server.server_close()

    if "error" in result:
        raise SystemExit(f"Authorization denied: {result['error']}")
    if not result.get("code"):
        raise SystemExit("No authorization code received. Try again.")
    if result.get("state") != state:
        raise SystemExit("State mismatch — possible CSRF. Try again.")

    tokens = _exchange_code(result["code"], verifier, client_id)
    refresh_token = tokens["refresh_token"]

    set_key(str(ENV_PATH), "ETSY_REFRESH_TOKEN", refresh_token)
    print(f"\nRefresh token saved to {ENV_PATH}")
    print("\nNext steps:")
    print("  1. Add these to GitHub Secrets (Settings → Secrets → Actions):")
    print("     ETSY_API_KEY, ETSY_CLIENT_ID, ETSY_REFRESH_TOKEN")
    print("  2. Run: python market-research/main.py --config market-research/config/shops.yaml")


if __name__ == "__main__":
    main()
